
import asyncio
import logging
import re
from datetime import date
from io import BytesIO

from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from pdf_reader import extract_text_from_pdf
from llm.structured_extractor import (
    extract_resume_data,
    extract_job_data,
    generate_feedback,
)
from llm.matcher import (
    match_requirements_detailed,
    assess_relevance,
    degree_field_fits,
)
from scoring_engine import (
    calculate_skills_score,
    calculate_experience_score,
    calculate_education_score,
    calculate_projects_score,
    calculate_keywords_score,
    calculate_final_score,
)

router = APIRouter()
logger = logging.getLogger(__name__)

MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()

MONTH = (
    r"(?:(?:"
    + "|".join(MONTHS)
    + r")[a-z]*\.?\s*[,/]?\s*|(?:0?[1-9]|1[0-2])\s*/\s*)?"
)

DATE_RANGE = re.compile(
    rf"\b({MONTH})((?:19|20)\d{{2}})\s*"
    rf"(?:-|–|—|\bto\b)\s*"
    rf"(?:({MONTH})((?:19|20)\d{{2}})|"
    rf"(present|current|now|ongoing|till date|to date))",
    re.IGNORECASE,
)

EDUCATION_PATTERNS = {
    "high school": r"high school|intermediate|secondary school|matric",
    "diploma": r"diploma|associate degree",
    "bachelor": (
        r"bachelor|\b(?:bs|bsc|bscs|bsse|bsit|bsds|bsai|btech|ba)\b"
    ),
    "master": r"\bmaster|\b(?:mba|ms|msc|mscs|mtech)\b",
    "phd": r"\b(?:phd|doctorate|doctoral)\b",
}


def convert_to_dict(data):
    if isinstance(data, dict):
        return data

    if hasattr(data, "model_dump"):
        return data.model_dump()

    if hasattr(data, "dict"):
        return data.dict()

    raise TypeError("Unsupported data format returned by extractor.")


def clean_string_list(items):
    if not isinstance(items, (list, tuple, set)):
        return []

    return [
        item.strip()
        for item in items
        if isinstance(item, str) and item.strip()
    ]


def normalize_text(value):
    return " ".join(
        str(value or "").casefold().replace("-", " ").split()
    )


def month_index(month, year):
    month = month.strip(" /.,").lower()

    number = (
        int(month)
        if month.isdigit()
        else MONTHS.index(month[:3]) + 1 if month else 1
    )

    return int(year) * 12 + number - 1


def extract_experience_years(experience_list):
    """Calculate union of employment months; overlapping jobs are not double-counted."""
    records = clean_string_list(experience_list)

    if not records:
        return 0.0

    worked_months = set()
    stated = []

    today = date.today()
    current_month = today.year * 12 + today.month - 1

    for text in records:
        for value in re.findall(
            r"(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)",
            text,
            re.I,
        ):
            try:
                number = float(value)

                if number >= 0:
                    stated.append(number)

            except ValueError:
                pass

        for match in DATE_RANGE.findall(text):
            m1, y1, m2, y2, ongoing = match

            try:
                start = month_index(m1, y1)

                end = (
                    current_month + 1
                    if ongoing
                    else month_index(m2, y2) + 1
                )

                if end > start:
                    worked_months.update(range(start, end))

            except (ValueError, IndexError):
                logger.warning(
                    "Could not parse employment date range: %s",
                    text,
                )

    calculated_years = round(len(worked_months) / 12, 2)

    return max(calculated_years, max(stated, default=0.0))


def normalize_education(education_list):
    """Detect the highest education level, including punctuated degree abbreviations."""
    detected = []

    for item in clean_string_list(education_list):
        normalized = item.casefold()

        # Convert B.S. -> BS, B.Sc. -> BSc, M.S. -> MS, Ph.D. -> PhD.
        normalized = re.sub(
            r"(?<=\w)\.(?=\w)",
            "",
            normalized,
        )

        for level, pattern in EDUCATION_PATTERNS.items():
            if re.search(pattern, normalized, re.I):
                detected.append(level)

    order = {
        "high school": 1,
        "diploma": 2,
        "bachelor": 3,
        "master": 4,
        "phd": 5,
    }

    return max(detected, key=order.get) if detected else "none"


def extract_gpa(resume):
    """Prefer explicit numeric schema value; otherwise parse explicit GPA text."""
    value = resume.get("gpa")

    try:
        if value is not None:
            return float(value)

    except (TypeError, ValueError):
        pass

    for item in clean_string_list(resume.get("education", [])):
        match = re.search(
            r"\b(?:GPA|CGPA)\s*[:=]?\s*"
            r"(\d+(?:\.\d+)?)\s*(?:/\s*(\d+(?:\.\d+)?))?",
            item,
            re.I,
        )

        if match:
            numerator = float(match.group(1))
            denominator = (
                float(match.group(2))
                if match.group(2)
                else None
            )

            # Preserve a raw 4.0 scale value; do not convert unknown scales.
            return (
                numerator
                if denominator is None or denominator == 4.0
                else None
            )

    return None


def validate_job_extraction(job):
    fields = (
        "required_skills",
        "preferred_skills",
        "required_education",
        "responsibilities",
        "required_certifications",
        "preferred_certifications",
    )

    has_requirements = any(
        clean_string_list(job.get(field, []))
        for field in fields
    )

    if (
        not has_requirements
        and job.get("required_experience_years") is None
    ):
        raise HTTPException(
            status_code=422,
            detail=(
                "Could not extract meaningful requirements "
                "from the job description."
            ),
        )


def build_requirement_list(job):
    fields = (
        "required_skills",
        "preferred_skills",
        "responsibilities",
        "required_certifications",
        "preferred_certifications",
    )

    output = []
    seen = set()

    for field in fields:
        for item in clean_string_list(job.get(field, [])):
            key = normalize_text(item)

            if key and key not in seen:
                seen.add(key)
                output.append(item)

    return output


def get_matched_evidence(results):
    output = {}

    if not isinstance(results, dict):
        return output

    for requirement, record in results.items():
        if (
            isinstance(record, dict)
            and record.get("match_type") in {"exact", "related"}
        ):
            evidence = record.get("evidence")

            if isinstance(evidence, str) and evidence.strip():
                output[requirement] = {
                    "match_type": record["match_type"],
                    "matched_option": record.get("matched_option"),
                    "evidence": evidence,
                }

    return output


def get_relevant_records(assessments):
    if not isinstance(assessments, list):
        return []

    return [
        item["item"]
        for item in assessments
        if (
            isinstance(item, dict)
            and item.get("relevance") in {"direct", "transferable"}
            and isinstance(item.get("item"), str)
        )
    ]


def split_experience_assessments(assessments):
    direct = []
    transferable = []

    for record in assessments if isinstance(assessments, list) else []:
        if (
            not isinstance(record, dict)
            or not isinstance(record.get("item"), str)
        ):
            continue

        if record.get("relevance") == "direct":
            direct.append(record["item"])

        elif record.get("relevance") == "transferable":
            transferable.append(record["item"])

    return direct, transferable


def years_since_graduation(resume):
    """
    Calculate years since graduation.

    When education contains a date range, use its ending year rather
    than the starting year.
    """
    year = resume.get("graduation_year")

    if year is None:
        education_items = clean_string_list(
            resume.get("education", [])
        )

        graduation_years = []

        for item in education_items:
            date_range = re.search(
                r"\b((?:19|20)\d{2})\s*"
                r"(?:-|–|—|\bto\b)\s*"
                r"((?:19|20)\d{2})\b",
                item,
                re.I,
            )

            if date_range:
                graduation_years.append(
                    int(date_range.group(2))
                )
                continue

            years = re.findall(
                r"\b((?:19|20)\d{2})\b",
                item,
            )

            if years:
                graduation_years.append(int(years[-1]))

        if graduation_years:
            year = max(graduation_years)

    try:
        year = int(year)

        if year < 1900 or year > date.today().year:
            return None

        return float(max(0, date.today().year - year))

    except (TypeError, ValueError):
        return None


async def run_analysis(extracted_text: str, job_description: str):
    try:
        resume_result, job_result = await asyncio.gather(
            run_in_threadpool(
                extract_resume_data,
                extracted_text,
            ),
            run_in_threadpool(
                extract_job_data,
                job_description.strip(),
            ),
        )

        resume = convert_to_dict(resume_result)
        job = convert_to_dict(job_result)

        validate_job_extraction(job)

        resume_skills = clean_string_list(
            resume.get("skills", [])
        )
        resume_jobs = clean_string_list(
            resume.get("experience", [])
        )
        resume_projects = clean_string_list(
            resume.get("projects", [])
        )
        resume_certs = clean_string_list(
            resume.get("certifications", [])
        )
        resume_education = clean_string_list(
            resume.get("education", [])
        )

        required_skills = clean_string_list(
            job.get("required_skills", [])
        )
        preferred_skills = clean_string_list(
            job.get("preferred_skills", [])
        )
        responsibilities = clean_string_list(
            job.get("responsibilities", [])
        )
        required_certs = clean_string_list(
            job.get("required_certifications", [])
        )
        preferred_certs = clean_string_list(
            job.get("preferred_certifications", [])
        )

        all_skills = list(
            dict.fromkeys(required_skills + preferred_skills)
        )
        all_certs = list(
            dict.fromkeys(required_certs + preferred_certs)
        )
        all_keywords = list(
            dict.fromkeys(responsibilities)
        )

        # ==========================================
        # EMPLOYMENT RELEVANCE
        # ==========================================

        employment_assessments = (
            await run_in_threadpool(
                assess_relevance,
                resume_jobs,
                job_description,
                "job",
            )
            if resume_jobs
            else []
        )

        direct_jobs, transferable_jobs = (
            split_experience_assessments(
                employment_assessments
            )
        )

        direct_years = (
            extract_experience_years(direct_jobs)
            if direct_jobs
            else 0.0
        )

        transferable_years = (
            extract_experience_years(transferable_jobs)
            if transferable_jobs
            else 0.0
        )

        relevant_jobs = get_relevant_records(
            employment_assessments
        )

        relevant_years = (
            extract_experience_years(relevant_jobs)
            if relevant_jobs
            else None
        )

        # ==========================================
        # PROJECT RELEVANCE
        # ==========================================

        project_assessments = (
            await run_in_threadpool(
                assess_relevance,
                resume_projects,
                job_description,
                "project",
            )
            if resume_projects
            else []
        )

        relevant_projects = get_relevant_records(
            project_assessments
        )

        # ==========================================
        # EDUCATION FIELD MATCH
        # ==========================================

        degree_field_match = None

        required_education = clean_string_list(
            job.get("required_education", [])
        )

        required_field = job.get(
            "required_education_field"
        )

        field_requirement = (
            [required_field]
            if (
                isinstance(required_field, str)
                and required_field.strip()
            )
            else required_education
        )

        if field_requirement and resume_education:
            degree_field_match = await run_in_threadpool(
                degree_field_fits,
                resume_education,
                field_requirement,
            )

        # ==========================================
        # REQUIREMENT MATCHING
        # ==========================================

        requirements = build_requirement_list(job)

        match_results = (
            await run_in_threadpool(
                match_requirements_detailed,
                requirements,
                extracted_text,
            )
            if requirements
            else {}
        )

        # ==========================================
        # SKILLS SCORE
        # ==========================================

        skill_score = calculate_skills_score(
            resume_skills,
            all_skills,
            preferred_skills,
            match_results,
        )

        # ==========================================
        # JOB LEVEL COMPATIBILITY
        # ==========================================

        job_level_assessment = {
            "fresh_graduate_required": job.get(
                "fresh_graduate_required"
            ),
            "fresh_graduate_max_years_since_graduation": (
                job.get(
                    "fresh_graduate_max_years_since_graduation"
                )
            ),
            "years_since_graduation": years_since_graduation(
                resume
            ),
            "candidate_is_fresh_graduate": resume.get(
                "candidate_is_fresh_graduate"
            ),
        }

        # ==========================================
        # EXPERIENCE SCORE
        # ==========================================

        experience_score = calculate_experience_score(
            resume_experience=relevant_years,
            job_experience=job.get(
                "required_experience_years"
            ),
            direct_experience=(
                direct_years if resume_jobs else None
            ),
            transferable_experience=(
                transferable_years if resume_jobs else None
            ),
            job_level_assessment=job_level_assessment,
            employment_assessments=employment_assessments,
        )

        # ==========================================
        # EDUCATION SCORE
        # ==========================================

        education_score = calculate_education_score(
            resume_education=resume_education,
            job_education=required_education,
            degree_field_match=degree_field_match,
            candidate_gpa=extract_gpa(resume),
            minimum_gpa=job.get("minimum_gpa"),
        )

        # ==========================================
        # PROJECTS SCORE
        # ==========================================

        projects_score = calculate_projects_score(
            resume_projects=resume_projects,
            resume_certificates=resume_certs,
            job_certificates=required_certs,
            preferred_certificates=preferred_certs,
            project_assessments=project_assessments,
            certificate_matches=match_results,
        )

        # ==========================================
        # KEYWORDS SCORE
        # ==========================================

        keyword_score = calculate_keywords_score(
            resume_keywords=[],
            job_keywords=all_keywords,
            keyword_matches=match_results,
        )

        # ==========================================
        # FINAL SCORE
        # ==========================================

        score_result = calculate_final_score(
            skills_score=skill_score,
            experience_score=experience_score,
            education_score=education_score,
            projects_score=projects_score,
            keywords_score=keyword_score,
        )

        category_scores = score_result["category_scores"]

        status = {
            name: item["status"]
            for name, item in category_scores.items()
        }

        compatibility = experience_score.get(
            "job_level_compatibility",
            {
                "status": "not_assessed",
                "compatibility": None,
            },
        )

        evidence = get_matched_evidence(match_results)

        # ==========================================
        # FEEDBACK
        # ==========================================

        feedback_context = {
            **score_result,
            "assessment_status": status,
            "skill_match_results": match_results,
            "match_evidence": evidence,
            "project_assessments": project_assessments,
            "employment_assessments": employment_assessments,
            "job_level_compatibility": compatibility,
            "location_assessment": {
                "job_location": job.get("job_location"),
                "candidate_location": resume.get("address"),
                "status": "not_assessed",
                "reason": (
                    "Location compatibility is not inferred "
                    "without relocation, remote-work, or "
                    "commuting preferences."
                ),
            },
        }

        feedback = await run_in_threadpool(
            generate_feedback,
            resume,
            job,
            feedback_context,
        )

        logger.info(
            "Resume analysis completed. Score=%s coverage=%s",
            score_result["final_score"],
            score_result["assessment_coverage"],
        )

        return {
            "status": "success",
            "message": "Resume analysis completed successfully.",
            "overall_score": score_result["final_score"],
            "earned_points": score_result["earned_points"],
            "maximum_score": score_result["maximum_score"],
            "assessed_weight": score_result["assessed_weight"],
            "assessment_coverage": score_result[
                "assessment_coverage"
            ],
            "score_breakdown": category_scores,
            "assessment_status": status,
            "skills_analysis": {
                "matched_skills": category_scores[
                    "skills"
                ].get("matched_skills", []),
                "related_skills": category_scores[
                    "skills"
                ].get("related_skills", []),
                "missing_skills": category_scores[
                    "skills"
                ].get("missing_skills", []),
                "unassessed_skills": category_scores[
                    "skills"
                ].get("unassessed_skills", []),
            },
            "match_evidence": evidence,
            "relevant_projects": relevant_projects,
            "project_assessments": project_assessments,
            "employment_assessments": employment_assessments,
            "experience_analysis": {
                "total_relevant_experience_years": relevant_years,
                "direct_experience_years": (
                    direct_years if resume_jobs else None
                ),
                "transferable_experience_years": (
                    transferable_years if resume_jobs else None
                ),
                "required_experience_years": job.get(
                    "required_experience_years"
                ),
            },
            "job_level_compatibility": compatibility,
            "location_assessment": feedback_context[
                "location_assessment"
            ],
            "feedback": feedback,
            "resume_information": resume,
            "job_information": job,
        }

    except HTTPException:
        raise

    except Exception as exc:
        logger.exception("Resume analysis failed.")

        raise HTTPException(
            status_code=500,
            detail=(
                "An unexpected error occurred while "
                "analyzing the resume."
            ),
        ) from exc


@router.post("/analyze")
async def analyze_resume(
    resume_file: UploadFile = File(...),
    job_description: str = Form(...),
):
    if (
        not resume_file.filename
        or not resume_file.filename.lower().endswith(".pdf")
    ):
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are allowed.",
        )

    if not job_description or not job_description.strip():
        raise HTTPException(
            status_code=400,
            detail="Job description cannot be empty.",
        )

    try:
        content = await resume_file.read()

        if not content:
            raise HTTPException(
                status_code=400,
                detail="Uploaded PDF is empty.",
            )

        if b"%PDF" not in content[:1024]:
            raise HTTPException(
                status_code=400,
                detail="Invalid PDF file.",
            )

        text = await run_in_threadpool(
            extract_text_from_pdf,
            BytesIO(content),
        )

        if not text or not text.strip():
            raise HTTPException(
                status_code=422,
                detail=(
                    "No readable text found in the PDF. "
                    "The document may be scanned or image-based."
                ),
            )

        return await run_analysis(
            text,
            job_description,
        )

    except HTTPException:
        raise

    except Exception as exc:
        logger.exception("PDF resume analysis failed.")

        raise HTTPException(
            status_code=500,
            detail=(
                "An unexpected error occurred while "
                "analyzing the PDF."
            ),
        ) from exc


class TextResume(BaseModel):
    resume_text: str
    job_description: str


@router.post(
    "/analyze-text",
    operation_id="analyze_resume_text",
)
async def analyze_resume_text(data: TextResume):
    if not data.resume_text or not data.resume_text.strip():
        raise HTTPException(
            status_code=400,
            detail="Resume text cannot be empty.",
        )

    if (
        not data.job_description
        or not data.job_description.strip()
    ):
        raise HTTPException(
            status_code=400,
            detail="Job description cannot be empty.",
        )

    return await run_analysis(
        data.resume_text,
        data.job_description,
    )
