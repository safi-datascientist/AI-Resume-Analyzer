import logging
import re
from datetime import date
from io import BytesIO

from fastapi import (
    APIRouter,
    UploadFile,
    File,
    Form,
    HTTPException
)

from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from pdf_reader import extract_text_from_pdf

from llm.structured_extractor import (
    extract_resume_data,
    extract_job_data,
    generate_feedback
)

from scoring_engine import calculate_final_score


# ==========================================
# CONFIGURATION
# ==========================================

router = APIRouter()

logger = logging.getLogger(__name__)

MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()

# Optional month before a year: "Mar 2021", "March, 2021" or "03/2021"
MONTH = (
    r"(?:(?:" + "|".join(MONTHS) + r")[a-z]*\.?,?\s*"
    r"|(?:0?[1-9]|1[0-2])\s*/\s*)?"
)

DATE_RANGE = re.compile(
    rf"\b({MONTH})((?:19|20)\d{{2}})\s*(?:-|–|—|\bto\b)\s*"
    rf"(?:({MONTH})((?:19|20)\d{{2}})|(present|current|now))",
    re.IGNORECASE
)

EDUCATION_LEVELS = {
    "high school": 1,
    "diploma": 2,
    "bachelor's": 3,
    "master's": 4,
    "phd": 5
}

EDUCATION_PATTERNS = {
    "high school": r"high school|intermediate",
    "diploma": r"diploma",
    "bachelor's": (
        r"bachelor|\b(?:bs|bsc|bscs|bsse|bsit|bsds|bsai|btech)\b"
        r"|\bb\.\s?(?:s|sc|tech|e)\b"
    ),
    "master's": r"\bmaster|\b(?:mba|ms|msc|mscs|mtech)\b|\bm\.\s?(?:s|sc|tech)\b",
    "phd": r"\bph\.?\s?d\b|doctorate"
}


# ==========================================
# HELPER FUNCTIONS
# ==========================================

def convert_to_dict(data):
    """Convert Pydantic models into dictionaries."""

    if hasattr(data, "model_dump"):
        return data.model_dump()

    if hasattr(data, "dict"):
        return data.dict()

    if isinstance(data, dict):
        return data

    raise TypeError(
        "Unsupported data format returned by extractor."
    )


def clean_string_list(items):
    """Keep only non-empty strings."""

    if not isinstance(items, list):
        return []

    return [
        item.strip()
        for item in items
        if isinstance(item, str) and item.strip()
    ]


def month_index(month, year):
    """Turn a month and year into a running month number."""

    month = month.strip(" /.,").lower()

    if month.isdigit():
        number = int(month)
    elif month:
        number = MONTHS.index(month[:3]) + 1
    else:
        number = 1

    return int(year) * 12 + number - 1


def extract_experience_years(experience_list):
    """
    Return the larger of:
    - the highest stated duration ("3 years"), or
    - the time covered by date ranges ("2021 - Present").

    A year without a month is read as January.
    Overlapping jobs are counted once.
    """

    stated = [0.0]
    worked = set()
    today = date.today()

    for text in clean_string_list(experience_list):

        stated.extend(
            float(value)
            for value in re.findall(
                r"(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)",
                text,
                re.IGNORECASE
            )
        )

        for m1, y1, m2, y2, ongoing in DATE_RANGE.findall(text):

            start = month_index(m1, y1)

            end = (
                today.year * 12 + today.month - 1
                if ongoing
                else month_index(m2, y2)
            )

            worked.update(range(start, end))

    return max(max(stated), round(len(worked) / 12, 1))


def normalize_education(education_list, required=False):
    """
    Resume: return the highest level held.
    Job (required=True): return the lowest level accepted,
    so "Bachelor's or Master's" means Bachelor's.
    """

    detected = [
        level
        for text in clean_string_list(education_list)
        for level, pattern in EDUCATION_PATTERNS.items()
        if re.search(pattern, text.casefold())
    ]

    if not detected:
        return "none"

    pick = min if required else max

    return pick(detected, key=EDUCATION_LEVELS.get)


def normalize_text(text):
    """Ignore capitals, hyphens and extra spaces."""

    return " ".join(text.casefold().replace("-", " ").split())


def term_variants(term):
    """'Convolutional neural networks (CNNs)' also matches 'CNN'."""

    term = normalize_text(term)

    variants = {
        term,
        re.sub(r"\s*\([^)]*\)", "", term).strip()
    }

    variants.update(
        inside.strip()
        for inside in re.findall(r"\(([^),]+)\)", term)
    )

    # Treat singular and plural as the same
    return {
        v[:-1] if len(v) > 3 and v.endswith("s") else v
        for v in variants
        if v
    }


def find_supported_terms(job_terms, resume_items, resume_text):
    """
    Return the job terms that the resume supports, spelled as
    the job spells them, so the scoring engine can match them.
    """

    text = normalize_text(resume_text + " " + " ".join(resume_items))

    listed = set().union(*map(term_variants, resume_items))

    found = []

    for term in job_terms:

        for variant in term_variants(term):

            # Very short names (R, C, Go) must be listed as skills
            in_text = len(variant) > 2 and re.search(
                rf"(?<![\w+#]){re.escape(variant)}s?(?![\w+#])",
                text
            )

            if variant in listed or in_text:
                found.append(term)
                break

    return found


def validate_job_extraction(job):
    """Ensure meaningful job requirements were extracted."""

    requirement_fields = [
        "required_skills",
        "preferred_skills",
        "required_education",
        "responsibilities",
        "required_certifications",
        "preferred_certifications"
    ]

    has_requirements = any(
        clean_string_list(job.get(field, []))
        for field in requirement_fields
    )

    has_experience_requirement = (
        job.get("required_experience_years") is not None
    )

    if not has_requirements and not has_experience_requirement:

        raise HTTPException(
            status_code=422,
            detail=(
                "Could not extract meaningful requirements "
                "from the job description."
            )
        )


# ==========================================
# SHARED ANALYSIS (used by both endpoints)
# ==========================================

async def run_analysis(extracted_text: str, job_description: str):

    try:

        # STEP 4: Extract resume information
        resume_data = await run_in_threadpool(
            extract_resume_data,
            extracted_text
        )

        # STEP 5: Extract job information
        job_data = await run_in_threadpool(
            extract_job_data,
            job_description.strip()
        )

        # STEP 6: Convert to dictionaries
        resume = convert_to_dict(resume_data)
        job = convert_to_dict(job_data)

        validate_job_extraction(job)

        # STEP 7: Prepare scoring inputs
        resume_skills = clean_string_list(resume.get("skills", []))
        resume_jobs = clean_string_list(resume.get("experience", []))
        resume_projects = clean_string_list(resume.get("projects", []))
        resume_certificates = clean_string_list(
            resume.get("certifications", [])
        )

        job_skills = (
            clean_string_list(job.get("required_skills", []))
            + clean_string_list(job.get("preferred_skills", []))
        )

        job_keywords = (
            job_skills
            + clean_string_list(job.get("responsibilities", []))
            + clean_string_list(job.get("required_certifications", []))
            + clean_string_list(job.get("preferred_certifications", []))
        )

        resume_keywords = (
            resume_skills
            + resume_jobs
            + resume_projects
            + resume_certificates
        )

        # Count job terms found anywhere in the resume
        matched_skill_terms = find_supported_terms(
            job_skills,
            resume_skills,
            extracted_text
        )

        matched_keyword_terms = find_supported_terms(
            job_keywords,
            resume_keywords,
            extracted_text
        )

        resume_experience = extract_experience_years(resume_jobs)

        job_experience = job.get("required_experience_years")

        resume_education = normalize_education(
            resume.get("education", [])
        )

        job_education = normalize_education(
            job.get("required_education", []),
            required=True
        )

        # STEP 8: Debug inputs
        logger.info("Resume experience: %s", resume_experience)
        logger.info("Job experience: %s", job_experience)
        logger.info("Resume education: %s", resume_education)
        logger.info("Job education: %s", job_education)
        logger.info("Matched skills: %s", matched_skill_terms)

        # STEP 9: Calculate final score
        score_result = calculate_final_score(
            resume_skills=resume_skills + matched_skill_terms,
            job_skills=job_skills,
            resume_experience=resume_experience,
            job_experience=job_experience,
            resume_education=resume_education,
            job_education=job_education,
            resume_projects=resume_projects,
            resume_certificates=resume_certificates,
            resume_keywords=resume_keywords + matched_keyword_terms,
            job_keywords=job_keywords,
            preferred_skills=clean_string_list(
                job.get("preferred_skills", [])
            ),
            job_certificates=clean_string_list(
                job.get("required_certifications", [])
                + job.get("preferred_certifications", [])
            )
        )

        # STEP 10: Skills analysis
        skill_details = score_result["category_details"]["skills"]

        # STEP 11: Generate AI feedback
        feedback = await run_in_threadpool(
            generate_feedback,
            resume,
            job,
            score_result
        )

        # STEP 12: Assessment status
        assessment_status = {
            category: details["status"]
            for category, details
            in score_result["category_details"].items()
        }

        # STEP 13: API response
        return {
            "status": "success",
            "message": "Resume analysis completed successfully!",
            "overall_score": score_result["final_score"],
            "maximum_score": score_result["maximum_score"],
            "assessment_coverage": score_result["assessment_coverage"],
            "score_breakdown": score_result["category_details"],
            "assessment_status": assessment_status,
            "skills_analysis": {
                "matched_skills": skill_details["matched_skills"],
                "missing_skills": skill_details["missing_skills"]
            },
            "feedback": feedback,
            "resume_information": resume,
            "job_information": job
        }

    except HTTPException:
        raise

    except Exception as e:

        logger.exception("Resume analysis failed.")

        raise HTTPException(
            status_code=500,
            detail=(
                "An unexpected error occurred "
                "while analyzing the resume."
            )
        ) from e


# ==========================================
# ANALYZE RESUME ENDPOINT (PDF)
# ==========================================

@router.post("/analyze")
async def analyze_resume(
    resume_file: UploadFile = File(...),
    job_description: str = Form(...)
):

    # STEP 1: Validate input
    if (
        not resume_file.filename
        or not resume_file.filename.lower().endswith(".pdf")
    ):
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are allowed."
        )

    if not job_description or not job_description.strip():
        raise HTTPException(
            status_code=400,
            detail="Job description cannot be empty."
        )

    try:

        # STEP 2: Read PDF
        pdf_content = await resume_file.read()

        if not pdf_content:
            raise HTTPException(
                status_code=400,
                detail="Uploaded PDF is empty."
            )

        if b"%PDF" not in pdf_content[:1024]:
            raise HTTPException(
                status_code=400,
                detail="Invalid PDF file."
            )

        # STEP 3: Extract PDF text
        extracted_text = await run_in_threadpool(
            extract_text_from_pdf,
            BytesIO(pdf_content)
        )

        if not extracted_text or not extracted_text.strip():
            raise HTTPException(
                status_code=422,
                detail=(
                    "No readable text found in the PDF. "
                    "The document may be scanned or image-based."
                )
            )

        return await run_analysis(extracted_text, job_description)

    except HTTPException:
        raise

    except Exception as e:

        logger.exception("Resume analysis failed.")

        raise HTTPException(
            status_code=500,
            detail=(
                "An unexpected error occurred "
                "while analyzing the resume."
            )
        ) from e


# ==========================================
# ANALYZE RESUME ENDPOINT (TEXT, for MCP)
# ==========================================

class TextResume(BaseModel):
    resume_text: str
    job_description: str


@router.post("/analyze-text", operation_id="analyze_resume_text")
async def analyze_resume_text(data: TextResume):
    """Analyze plain resume text against a job description and return a scored report."""

    if not data.resume_text.strip():
        raise HTTPException(status_code=400, detail="Resume text cannot be empty.")

    if not data.job_description.strip():
        raise HTTPException(status_code=400, detail="Job description cannot be empty.")

    return await run_analysis(data.resume_text, data.job_description)