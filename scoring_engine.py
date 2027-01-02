import math
import re
from typing import Any, Dict, List, Optional, Set

SKILLS_WEIGHT = 35
EXPERIENCE_WEIGHT = 25
EDUCATION_WEIGHT = 15
PROJECTS_WEIGHT = 15
KEYWORDS_WEIGHT = 10
TOTAL_WEIGHT = 100

REQUIRED_SHARE = 0.80
PREFERRED_SHARE = 0.20
EDUCATION_LEVEL_SHARE = 0.60
EDUCATION_FIELD_SHARE = 0.20
EDUCATION_GPA_SHARE = 0.20

TRANSFERABLE_EXPERIENCE_FACTOR = 0.70
RELATED_SKILL_FACTOR = 0.70
RELATED_KEYWORD_FACTOR = 0.70
RELATED_CERTIFICATE_FACTOR = 0.70

PROJECT_COMPONENT_SHARE = 0.70
CERTIFICATION_COMPONENT_SHARE = 0.30
REQUIRED_CERTIFICATION_SHARE = 0.80
PREFERRED_CERTIFICATION_SHARE = 0.20

PROJECT_RELEVANCE_SCORES = {
    "direct": 100.0,
    "transferable": 70.0,
    "not_relevant": 0.0,
}
EDUCATION_LEVELS = {
    "none": 0, "high school": 1, "diploma": 2,
    "bachelor": 3, "master": 4, "phd": 5,
}

# Points given when the job does not ask for a category at all.
# Set to None to leave such categories out of the score instead.
NOT_REQUIRED_CREDIT = 100.0

# Only "the job did not ask" reasons. Information that could not be
# verified never earns this credit.
NOT_REQUIRED_REASONS = {
    "The job states no minimum years of experience.",
    "The job does not specify an education requirement.",
    "No job responsibilities or keywords were provided.",
    "The job description contains no identifiable skills.",
}


# Added to the final score for every certificate on the resume
CERTIFICATE_BONUS = 0.5

# Responsibilities too general for any resume to prove
VAGUE_RESPONSIBILITY = re.compile(
    r"work(?:ing)? closely|with (?:a )?mentor|upcoming projects|"
    r"current campaigns|meaningful projects|tasks assigned"
)


UNVERIFIABLE = re.compile(
    r"positive attitude|proactive|work ethic|professionalism|punctual|"
    r"team player|communication (?:and|&|skill)|interpersonal|"
    r"active(?:ly)? listen|listener|quick learner|willing|passion for|"
    r"multitask|meet (?:tight )?deadlines|attentively|learn about"
)


def normalize_text(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).casefold().strip()
    text = re.sub(r"[\s\-_]+", " ", text)
    return re.sub(r"\s+", " ", text)


def normalize_items(items: Any) -> Set[str]:
    if isinstance(items, str):
        items = [items]
    if not isinstance(items, (list, tuple, set)):
        return set()
    return {normalize_text(x) for x in items if isinstance(x, str) and normalize_text(x)}


def safe_float(value: Any) -> Optional[float]:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (TypeError, ValueError, OverflowError):
        return None


def clamp(value: float, minimum: float = 0.0, maximum: float = 100.0) -> float:
    return max(minimum, min(float(value), maximum))


def normalize_match_type(value: Any) -> str:
    if not isinstance(value, str):
        return "unassessed"
    value = value.strip().casefold().replace("-", "_").replace(" ", "_")
    if value in {"exact", "related"}:
        return value
    if value in {"none", "missing", "no_match"}:
        return "none"
    return "unassessed"


def normalize_relevance(value: Any) -> str:
    if not isinstance(value, str):
        return "unassessed"
    value = value.strip().casefold().replace("-", "_").replace(" ", "_")
    return value if value in {*PROJECT_RELEVANCE_SCORES, "unassessed"} else "unassessed"


def get_nested_assessment(item: Any) -> Dict[str, Any]:
    if not isinstance(item, dict):
        return {}
    nested = item.get("assessment")
    return nested if isinstance(nested, dict) else item


def get_assessment_match_type(item: Any) -> str:
    data = get_nested_assessment(item)
    return normalize_match_type(data.get("match_type") or data.get("classification") or data.get("match"))


def get_assessment_relevance(item: Any) -> str:
    data = get_nested_assessment(item)
    return normalize_relevance(data.get("relevance") or data.get("classification"))


def get_assessment_evidence(item: Any) -> str:
    value = get_nested_assessment(item).get("evidence", "")
    return value.strip() if isinstance(value, str) else ""


def get_assessment_name(item: Any) -> str:
    if not isinstance(item, dict):
        return ""
    data = get_nested_assessment(item)
    for key in ("project_name", "name", "requirement", "project", "title", "item"):
        value = data.get(key) or item.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def find_normalized_key(mapping: Dict[str, Any], target: str) -> Any:
    if not isinstance(mapping, dict):
        return None
    wanted = normalize_text(target)
    return next((v for k, v in mapping.items() if isinstance(k, str) and normalize_text(k) == wanted), None)


def not_assessed(reason: str = "Insufficient information.") -> Dict[str, Any]:
    return {
        "match_percentage": None,
        "weighted_score": 0.0,
        "status": "not_assessed",
        "assessment_coverage": 0.0,
        "reason": reason,
    }


def assessed(percentage: float, weight: float, reason: Optional[str] = None,
             assessment_coverage: float = 100.0) -> Dict[str, Any]:
    coverage = clamp(assessment_coverage)
    effective_weight = weight * coverage / 100.0
    result = {
        "match_percentage": round(clamp(percentage), 2),
        "weighted_score": round(clamp(percentage) / 100.0 * effective_weight, 2),
        "status": "assessed",
        "assessment_coverage": round(coverage, 2),
        "effective_weight": round(effective_weight, 2),
    }
    if reason:
        result["reason"] = reason
    return result


def split_explicit_or_options(requirement: str) -> List[str]:
    if not isinstance(requirement, str):
        return []
    parts = re.split(r"\s+\bor\b\s+", requirement, flags=re.IGNORECASE)
    return [p.strip(" ,;") for p in parts if p.strip(" ,;")]


def calculate_skills_score(resume_skills: Any, job_skills: Any,
                           preferred_skills: Any = None,
                           match_results: Optional[Dict[str, dict]] = None) -> Dict[str, Any]:
    """Each explicit OR group is one requirement; partial matcher coverage is disclosed."""
    job = {x for x in normalize_items(job_skills) if not UNVERIFIABLE.search(x)}
    preferred = normalize_items(preferred_skills) & job
    required = job - preferred
    if not job:
        return not_assessed("The job description contains no identifiable skills.")

    results = match_results if isinstance(match_results, dict) else {}
    resume = normalize_items(resume_skills)
    scores, exact, related, missing, unknown = {}, [], [], [], []

    for requirement in job:
        record = find_normalized_key(results, requirement)
        if isinstance(record, dict):
            kind = get_assessment_match_type(record)
            if kind == "exact":
                scores[requirement] = 100.0
                exact.append(requirement)
            elif kind == "related":
                scores[requirement] = RELATED_SKILL_FACTOR * 100
                related.append(requirement)
            elif kind == "none":
                scores[requirement] = 0.0
                missing.append(requirement)
            else:
                unknown.append(requirement)
        elif results:
            unknown.append(requirement)
        elif requirement in resume:
            scores[requirement] = 100.0
            exact.append(requirement)
        else:
            # Missing from a short extracted skill list is not proof of absence.
            unknown.append(requirement)

    def group_score(group):
        known = [scores[x] for x in group if x in scores]
        return (sum(known) / len(known), len(known), len(group)) if known else (None, 0, len(group))

    req_score, req_known, req_total = group_score(required)
    pref_score, pref_known, pref_total = group_score(preferred)
    weighted = 0.0
    available = 0.0
    if req_score is not None:
        share = REQUIRED_SHARE * req_known / max(req_total, 1)
        weighted += req_score * share
        available += share
    if pref_score is not None:
        share = PREFERRED_SHARE * pref_known / max(pref_total, 1)
        weighted += pref_score * share
        available += share
    if available <= 0:
        result = not_assessed("No skill requirement has sufficient matching evidence.")
        result.update({"required_skills": sorted(required), "preferred_skills": sorted(preferred),
                       "matched_skills": sorted(exact), "related_skills": sorted(related),
                       "missing_skills": sorted(missing), "unassessed_skills": sorted(unknown)})
        return result

    percentage = weighted / available
    # Coverage is based on evaluated requirements, not only category presence.
    total_share = (REQUIRED_SHARE if required else 0) + (PREFERRED_SHARE if preferred else 0)
    coverage = available / total_share * 100 if total_share else 0
    result = assessed(percentage, SKILLS_WEIGHT, assessment_coverage=coverage)
    result.update({
        "required_score": round(req_score, 2) if req_score is not None else None,
        "preferred_score": round(pref_score, 2) if pref_score is not None else None,
        "required_skills": sorted(required), "preferred_skills": sorted(preferred),
        "matched_skills": sorted(exact), "related_skills": sorted(related),
        "missing_skills": sorted(missing), "unassessed_skills": sorted(unknown),
        "exact_match_count": len(exact), "related_match_count": len(related),
        "missing_count": len(missing),
    })
    return result


def calculate_job_level_compatibility(assessment: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Eligibility is a separate gate; never invent a universal 'fresh graduate' cutoff."""
    if not isinstance(assessment, dict):
        return {"status": "not_assessed", "compatibility": None,
                "reason": "Job-level requirements were not assessed."}
    fresh_required = assessment.get("fresh_graduate_required")
    candidate_fresh = assessment.get("candidate_is_fresh_graduate")
    max_years = safe_float(assessment.get("fresh_graduate_max_years_since_graduation"))
    years_since = safe_float(assessment.get("years_since_graduation"))

    if fresh_required is not True:
        return {"status": "not_required" if fresh_required is False else "not_assessed",
                "compatibility": None,
                "reason": "No explicit fresh-graduate eligibility rule was available."}
    if max_years is not None and years_since is not None:
        compatible = years_since <= max_years
        return {"status": "assessed", "compatibility": "high" if compatible else "low",
                "compatible": compatible, "years_since_graduation": years_since,
                "maximum_years_since_graduation": max_years}
    if isinstance(candidate_fresh, bool):
        return {"status": "assessed", "compatibility": "high" if candidate_fresh else "low",
                "compatible": candidate_fresh}
    return {"status": "not_assessed", "compatibility": None,
            "reason": "The job asks for a fresh graduate, but no employer-defined recency window or explicit candidate status is available."}


def calculate_experience_score(resume_experience: Any, job_experience: Any,
                               direct_experience: Any = None,
                               transferable_experience: Any = None,
                               job_level_assessment: Optional[Dict[str, Any]] = None,
                               employment_assessments: Any = None) -> Dict[str, Any]:
    job_level = calculate_job_level_compatibility(job_level_assessment)
    required = safe_float(job_experience)
    total_years = safe_float(resume_experience)
    direct = safe_float(direct_experience)
    transferable = safe_float(transferable_experience)
    for label, value in (("resume", total_years), ("direct", direct),
                         ("transferable", transferable), ("required", required)):
        if value is not None and value < 0:
            result = not_assessed(f"{label.title()} experience cannot be negative.")
            result["job_level_compatibility"] = job_level
            return result

    records = employment_assessments if isinstance(employment_assessments, (list, tuple)) else []
    rel_scores, unknown = [], []
    for record in records:
        relevance = get_assessment_relevance(record)
        if relevance == "unassessed":
            unknown.append(get_assessment_name(record) or "Unnamed employment")
        else:
            rel_scores.append(PROJECT_RELEVANCE_SCORES[relevance])

    relevance_score = sum(rel_scores) / len(rel_scores) if rel_scores else None

    if required is None:
        result = not_assessed("The job states no minimum years of experience.")
        result["job_level_compatibility"] = job_level
        return result

    employment_coverage = 100.0
    if records:
        employment_coverage = len(rel_scores) / len(records) * 100.0
        if not rel_scores:
            result = not_assessed("Employment relevance could not be assessed from the supplied records.")
            result["job_level_compatibility"] = job_level
            result["unassessed_employment"] = unknown
            return result
    if direct is None and transferable is None:
        result = not_assessed("Relevant experience duration could not be determined.")
        result["job_level_compatibility"] = job_level
        return result
    direct = max(0.0, direct or 0.0)
    transferable = max(0.0, transferable or 0.0)
    effective = direct + transferable * TRANSFERABLE_EXPERIENCE_FACTOR
    percentage = 100.0 if required == 0 else min(effective / required * 100.0, 100.0)
    result = assessed(percentage, EXPERIENCE_WEIGHT, assessment_coverage=employment_coverage)
    result.update({"required_years": round(required, 2), "direct_years": round(direct, 2),
                   "transferable_years": round(transferable, 2), "effective_years": round(effective, 2),
                   "experience_assessment_type": "duration",
                   "employment_relevance_score": round(relevance_score, 2) if relevance_score is not None else None,
                   "employment_assessments": list(records), "unassessed_employment": unknown,
                   "job_level_compatibility": job_level})
    return result


def normalize_education_level(value: Any) -> int:
    text = re.sub(r"(?<![a-z])([a-z])\.(?=[a-z])", r"\1", normalize_text(value))
    if re.search(r"\b(phd|ph\.d|doctorate|doctoral)\b", text): return 5
    if re.search(r"\b(master|masters|msc|mba|m\.sc|mscs)\b", text): return 4
    if re.search(r"\b(bachelor|bachelors|bsc|bscs|bcs|bsse|bsit|bsds|bsai|btech|bs|ba|b\.sc|b\.a)\b", text): return 3
    if re.search(r"\b(diploma|associate degree|associate)\b", text): return 2
    if re.search(r"\b(high school|secondary school|intermediate|matric)\b", text): return 1
    return 0


def normalize_education_requirements(value: Any) -> List[str]:
    if isinstance(value, str):
        return [value.strip()] if value.strip() else []
    if isinstance(value, (list, tuple, set)):
        return [x.strip() for x in value if isinstance(x, str) and x.strip()]
    return []


def calculate_education_score(resume_education: Any, job_education: Any,
                              degree_field_match: Optional[bool] = None,
                              candidate_gpa: Any = None,
                              minimum_gpa: Any = None) -> Dict[str, Any]:
    requirements = normalize_education_requirements(job_education)
    candidate = normalize_education_requirements(resume_education)
    if not requirements:
        return not_assessed("The job does not specify an education requirement.")
    candidate_levels = [normalize_education_level(x) for x in candidate]
    candidate_levels = [x for x in candidate_levels if x > 0]
    required_levels = [normalize_education_level(x) for x in requirements]
    required_levels = [x for x in required_levels if x > 0]
    if not candidate_levels or not required_levels:
        return not_assessed("Candidate or required education level could not be identified.")
    # Multiple listed job qualifications are accepted alternatives.
    comparisons = []
    for req in required_levels:
        diff = max(candidate_levels) - req
        score = 100.0 if diff >= 0 else 70.0 if diff == -1 else 30.0
        comparisons.append((score, req, max(candidate_levels), diff))
    level_score, req_level, cand_level, difference = max(comparisons, key=lambda x: x[0])

    dimensions = [(level_score, EDUCATION_LEVEL_SHARE)]
    field_score = None
    if degree_field_match is not None:
        field_score = 100.0 if degree_field_match else 0.0
        dimensions.append((field_score, EDUCATION_FIELD_SHARE))

    min_gpa = safe_float(minimum_gpa)
    gpa = safe_float(candidate_gpa)
    gpa_score = None
    if min_gpa is not None:
        if gpa is not None:
            gpa_score = 100.0 if gpa >= min_gpa else 0.0
            dimensions.append((gpa_score, EDUCATION_GPA_SHARE))
    else:
        # No GPA requirement: GPA is not part of the score.
        pass

    used_weight = sum(w for _, w in dimensions)
    percentage = sum(score * weight for score, weight in dimensions) / used_weight
    # Coverage reflects unavailable required dimensions. Field is relevant only
    # when a field is specified; the caller supplies None if it is not.
    required_weight = EDUCATION_LEVEL_SHARE
    if degree_field_match is not None:
        required_weight += EDUCATION_FIELD_SHARE
    if min_gpa is not None:
        required_weight += EDUCATION_GPA_SHARE
    coverage = used_weight / required_weight * 100 if required_weight else 100
    result = assessed(percentage, EDUCATION_WEIGHT, assessment_coverage=coverage)
    result.update({"candidate_level": cand_level, "required_level": req_level,
                   "level_difference": difference, "level_score": round(level_score, 2),
                   "field_score": field_score, "field_match": degree_field_match,
                   "candidate_gpa": gpa, "minimum_gpa": min_gpa, "gpa_score": gpa_score,
                   "education_comparisons": [{"score": x[0], "required_level": x[1],
                                              "candidate_level": x[2], "difference": x[3]} for x in comparisons]})
    return result


def calculate_certificate_group_score(requirements: Set[str], matches: Dict[str, dict],
                                      resume_certificates: Set[str]) -> Dict[str, Any]:
    if not requirements:
        return {"score": None, "matched": [], "related": [], "missing": [], "unassessed": []}
    scores, matched, related, missing, unknown = [], [], [], [], []
    for requirement in requirements:
        record = find_normalized_key(matches, requirement)
        if isinstance(record, dict):
            kind = get_assessment_match_type(record)
            if kind == "exact": matched.append(requirement); scores.append(100.0)
            elif kind == "related": related.append(requirement); scores.append(RELATED_CERTIFICATE_FACTOR * 100)
            elif kind == "none": missing.append(requirement); scores.append(0.0)
            else: unknown.append(requirement)
        elif requirement in resume_certificates:
            matched.append(requirement); scores.append(100.0)
        else:
            unknown.append(requirement)
    return {"score": sum(scores) / len(scores) if scores else None,
            "matched": matched, "related": related, "missing": missing, "unassessed": unknown}


def calculate_projects_score(resume_projects: Any, resume_certificates: Any = None,
                             job_certificates: Any = None, project_assessments: Any = None,
                             certificate_matches: Optional[Dict[str, dict]] = None,
                             preferred_certificates: Any = None) -> Dict[str, Any]:
    projects = [x for x in resume_projects if isinstance(x, str) and x.strip()] if isinstance(resume_projects, (list, tuple)) else []
    required_certs = normalize_items(job_certificates)
    preferred_certs = normalize_items(preferred_certificates) - required_certs
    resume_certs = normalize_items(resume_certificates)
    records = list(project_assessments) if isinstance(project_assessments, (list, tuple)) else []
    project_map = {}
    for record in records:
        if not isinstance(record, dict):
            continue
        idx = record.get("index")
        if isinstance(idx, int) and not isinstance(idx, bool) and 1 <= idx <= len(projects):
            project_map[idx] = record
    assessed_projects, unassessed_projects = [], []
    for index, project in enumerate(projects, 1):
        record = project_map.get(index)
        relevance = get_assessment_relevance(record) if record else "unassessed"
        if relevance == "unassessed":
            unassessed_projects.append(project[:120])
        else:
            assessed_projects.append({"name": get_assessment_name(record) or project[:120],
                                      "relevance": relevance,
                                      "score": PROJECT_RELEVANCE_SCORES[relevance],
                                      "evidence": get_assessment_evidence(record)})
    project_score = None
    project_coverage = len(assessed_projects) / len(projects) * 100 if projects else None
    if projects and assessed_projects:
        top = sorted(assessed_projects, key=lambda x: x["score"], reverse=True)[:3]
        project_score = sum(x["score"] for x in top) / len(top)

    matches = certificate_matches if isinstance(certificate_matches, dict) else {}
    required_result = calculate_certificate_group_score(required_certs, matches, resume_certs)
    preferred_result = calculate_certificate_group_score(preferred_certs, matches, resume_certs)
    if preferred_result["score"] == 0:
        preferred_result["score"] = None
    cert_parts, cert_weights = [], []
    if required_result["score"] is not None:
        cert_parts.append(required_result["score"] * REQUIRED_CERTIFICATION_SHARE)
        cert_weights.append(REQUIRED_CERTIFICATION_SHARE)
    if preferred_result["score"] is not None:
        cert_parts.append(preferred_result["score"] * PREFERRED_CERTIFICATION_SHARE)
        cert_weights.append(PREFERRED_CERTIFICATION_SHARE)
    cert_score = sum(cert_parts) / sum(cert_weights) if cert_weights else None

    components, weights = [], []
    if project_score is not None:
        project_weight = PROJECT_COMPONENT_SHARE * (project_coverage / 100.0)
        components.append(project_score * project_weight)
        weights.append(project_weight)
    cert_coverage = 100.0
    if required_certs or preferred_certs:
        known = (len(required_result["matched"]) + len(required_result["related"]) + len(required_result["missing"])
                 + len(preferred_result["matched"]) + len(preferred_result["related"]) + len(preferred_result["missing"]))
        total = len(required_certs) + len(preferred_certs)
        cert_coverage = known / total * 100 if total else 100
    if cert_score is not None:
        cert_weight = CERTIFICATION_COMPONENT_SHARE * cert_coverage / 100.0
        components.append(cert_score * cert_weight)
        weights.append(cert_weight)

    if not weights or sum(weights) == 0:
        result = not_assessed("Project and certification evidence could not be assessed.")
        percentage = None
    else:
        percentage = sum(components) / sum(weights)
        result = assessed(percentage, PROJECTS_WEIGHT)
        # Correct denominator for whichever components are applicable.
        applicable = (PROJECT_COMPONENT_SHARE if projects else 0) + (CERTIFICATION_COMPONENT_SHARE if required_certs or cert_score is not None else 0)
        result["assessment_coverage"] = round(sum(weights) / applicable * 100, 2) if applicable else 0

    result.update({
        "project_score": round(project_score, 2) if project_score is not None else None,
        "certification_score": round(cert_score, 2) if cert_score is not None else None,
        "assessed_projects": len(assessed_projects), "total_projects": len(projects),
        "project_assessment_coverage": round(project_coverage, 2) if project_coverage is not None else None,
        "project_assessments": assessed_projects, "unassessed_projects": unassessed_projects,
        "certificate_count": len(resume_certs),
        "matched_certificates": sorted(required_result["matched"] + preferred_result["matched"]),
        "related_certificates": sorted(required_result["related"] + preferred_result["related"]),
        "missing_certificates": sorted(required_result["missing"] + preferred_result["missing"]),
        "unassessed_certificates": sorted(required_result["unassessed"] + preferred_result["unassessed"]),
    })
    return result


def calculate_keywords_score(resume_keywords: Any, job_keywords: Any,
                             keyword_matches: Optional[Dict[str, dict]] = None) -> Dict[str, Any]:
    listed = normalize_items(job_keywords)
    if not listed:
        return not_assessed("No job responsibilities or keywords were provided.")
    job = {x for x in listed
           if not UNVERIFIABLE.search(x) and not VAGUE_RESPONSIBILITY.search(x)}
    if not job:
        # Left out of the score, without free points
        return not_assessed("The listed responsibilities are too general to verify.")
    matches = keyword_matches if isinstance(keyword_matches, dict) else {}
    scores, matched, related, missing, unknown = [], [], [], [], []
    for item in job:
        record = find_normalized_key(matches, item)
        if not isinstance(record, dict):
            unknown.append(item); continue
        kind = get_assessment_match_type(record)
        if kind == "exact": matched.append(item); scores.append(100.0)
        elif kind == "related": related.append(item); scores.append(RELATED_KEYWORD_FACTOR * 100)
        elif kind == "none": missing.append(item); scores.append(0.0)
        else: unknown.append(item)
    if not scores:
        result = not_assessed("No job responsibility has verified matching evidence.")
    else:
        coverage = len(scores) / len(job) * 100
        result = assessed(sum(scores) / len(scores), KEYWORDS_WEIGHT, assessment_coverage=coverage)
    result.update({"matched_keywords": sorted(matched), "related_keywords": sorted(related),
                   "missing_keywords": sorted(missing), "unassessed_keywords": sorted(unknown),
                   "matched_count": len(matched), "related_count": len(related),
                   "missing_count": len(missing)})
    return result


def calculate_final_score(skills_score=None, experience_score=None, education_score=None,
                          projects_score=None, keywords_score=None) -> Dict[str, Any]:
    categories = {
        "skills": (skills_score, SKILLS_WEIGHT),
        "experience": (experience_score, EXPERIENCE_WEIGHT),
        "education": (education_score, EDUCATION_WEIGHT),
        "projects": (projects_score, PROJECTS_WEIGHT),
        "keywords": (keywords_score, KEYWORDS_WEIGHT),
    }
    output, assessed_weight, earned_points = {}, 0.0, 0.0
    for name, (record, weight) in categories.items():
        record = record if isinstance(record, dict) else not_assessed()
        pct = safe_float(record.get("match_percentage"))
        coverage = safe_float(record.get("assessment_coverage"))
        if NOT_REQUIRED_CREDIT is not None and record.get("reason") in NOT_REQUIRED_REASONS:
            record = {**record, "status": "assessed", "not_required": True}
            pct, coverage = NOT_REQUIRED_CREDIT, 100.0
        if record.get("status") != "assessed" or pct is None:
            output[name] = {**record, "status": "not_assessed",
                            "match_percentage": None, "weighted_score": 0.0,
                            "effective_weight": 0.0}
            continue
        coverage = clamp(100.0 if coverage is None else coverage)
        effective_weight = weight * coverage / 100.0
        weighted = clamp(pct) / 100.0 * effective_weight
        output[name] = {**record, "status": "assessed", "match_percentage": round(clamp(pct), 2),
                        "assessment_coverage": round(coverage, 2),
                        "weighted_score": round(weighted, 2),
                        "effective_weight": round(effective_weight, 2)}
        assessed_weight += effective_weight
        earned_points += weighted
    final = earned_points / assessed_weight * 100 if assessed_weight else None
    certificates = projects_score.get("certificate_count", 0) if isinstance(projects_score, dict) else 0
    bonus = certificates * CERTIFICATE_BONUS
    if final is not None:
        final = min(final + bonus, 100.0)
    return {"final_score": round(final, 2) if final is not None else None,
            "earned_points": round(earned_points, 2), "maximum_score": TOTAL_WEIGHT,
            "assessed_weight": round(assessed_weight, 2),
            "assessment_coverage": round(assessed_weight / TOTAL_WEIGHT * 100, 2),
            "certificate_bonus": bonus,
            "category_scores": output}


def get_assessment_status(final_result: Dict[str, Any]) -> Dict[str, str]:
    categories = final_result.get("category_scores", {})
    if not isinstance(categories, dict):
        return {}
    return {name: ("assessed" if isinstance(item, dict) and item.get("status") == "assessed" else "not_assessed")
            for name, item in categories.items()}