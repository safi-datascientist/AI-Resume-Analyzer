import re


# ==========================================
# SCORING WEIGHTS
# ==========================================

SKILLS_WEIGHT = 35
EXPERIENCE_WEIGHT = 25
EDUCATION_WEIGHT = 15
PROJECTS_WEIGHT = 15
KEYWORDS_WEIGHT = 10

TOTAL_WEIGHT = 100

# Share of the skills score when a job lists both kinds
REQUIRED_SHARE = 0.8
PREFERRED_SHARE = 0.2

# Share of a phrase's words that one resume line must contain
PHRASE_MATCH_RATIO = 0.6

STOP_WORDS = {
    "a", "an", "and", "the", "of", "to", "in", "for", "with",
    "on", "or", "using", "through", "from", "their", "our"
}

EDUCATION_LEVELS = {
    "none": 0,
    "high school": 1,
    "diploma": 2,
    "bachelor's": 3,
    "master's": 4,
    "phd": 5
}


# ==========================================
# HELPER FUNCTIONS
# ==========================================

def normalize_text(text):

    if not isinstance(text, str):
        return ""

    return re.sub(r"\s+", " ", text.strip().casefold())


def normalize_items(items):

    if not isinstance(items, (list, tuple, set)):
        return set()

    return {
        normalize_text(item)
        for item in items
        if isinstance(item, str) and item.strip()
    }


def word_stems(text):
    """'Evaluating models' and 'model evaluation' give the same stems."""

    return {
        word[:5]
        for word in re.findall(r"[a-z0-9+#]+", text)
        if word not in STOP_WORDS
    }


def phrase_in_resume(phrase, resume_items):

    if phrase in resume_items:
        return True

    wanted = word_stems(phrase)

    # Single words are left to exact matching
    if len(wanted) < 2:
        return False

    return any(
        len(wanted & word_stems(item)) / len(wanted)
        >= PHRASE_MATCH_RATIO
        for item in resume_items
    )


def not_assessed(**extra):

    return {
        "match_percentage": None,
        "weighted_score": 0.0,
        "status": "not_assessed",
        **extra
    }


def assessed(percentage, weight, **extra):

    return {
        "match_percentage": round(percentage, 2),
        "weighted_score": round(percentage / 100 * weight, 2),
        "status": "assessed",
        **extra
    }


# ==========================================
# 1. SKILLS MATCH SCORE (35 POINTS)
# ==========================================

def calculate_skills_score(resume_skills, job_skills, preferred_skills=None):

    resume_skills = normalize_items(resume_skills)
    job_skills = normalize_items(job_skills)
    preferred = normalize_items(preferred_skills) & job_skills
    required = job_skills - preferred

    if not job_skills:
        return not_assessed(matched_skills=[], missing_skills=[])

    groups = [
        (group, share)
        for group, share in (
            (required, REQUIRED_SHARE),
            (preferred, PREFERRED_SHARE)
        )
        if group
    ]

    percentage = 100 * sum(
        len(group & resume_skills) / len(group) * share
        for group, share in groups
    ) / sum(share for _, share in groups)

    return assessed(
        percentage,
        SKILLS_WEIGHT,
        matched_skills=sorted(job_skills & resume_skills),
        missing_skills=sorted(job_skills - resume_skills)
    )


# ==========================================
# 2. EXPERIENCE MATCH SCORE (25 POINTS)
# ==========================================

def calculate_experience_score(resume_experience, job_experience):

    if job_experience is None:
        return not_assessed()

    try:
        resume_experience = float(resume_experience)
        job_experience = float(job_experience)

        if resume_experience < 0 or job_experience < 0:
            raise ValueError("Experience cannot be negative.")

    except (TypeError, ValueError):
        return {
            "match_percentage": None,
            "weighted_score": 0.0,
            "status": "invalid_input"
        }

    if job_experience == 0:
        percentage = 100.0
    else:
        percentage = min(resume_experience / job_experience * 100, 100.0)

    return assessed(percentage, EXPERIENCE_WEIGHT)


# ==========================================
# 3. EDUCATION MATCH SCORE (15 POINTS)
# ==========================================

def calculate_education_score(resume_education, job_education):

    resume_education = normalize_text(resume_education)
    job_education = normalize_text(job_education)

    if (
        resume_education not in EDUCATION_LEVELS
        or job_education not in EDUCATION_LEVELS
        or job_education == "none"
    ):
        return not_assessed()

    resume_level = EDUCATION_LEVELS[resume_education]
    job_level = EDUCATION_LEVELS[job_education]

    if resume_level == 0:
        percentage = 0.0
    elif resume_level >= job_level:
        percentage = 100.0
    elif resume_level == job_level - 1:
        percentage = 70.0
    else:
        percentage = 30.0

    return assessed(percentage, EDUCATION_WEIGHT)


# ==========================================
# 4. PROJECTS & ACHIEVEMENTS (15 POINTS)
# ==========================================

def calculate_projects_score(
    resume_projects,
    resume_certificates,
    job_certificates=None
):

    project_ratio = min(len(normalize_items(resume_projects)) / 3, 1.0)
    certificate_ratio = min(
        len(normalize_items(resume_certificates)) / 2, 1.0
    )

    if normalize_items(job_certificates):
        # Job mentions certifications: 10 + 5 points
        project_score = project_ratio * 10
        certificate_score = certificate_ratio * 5
    else:
        # Otherwise projects carry all 15 points
        project_score = project_ratio * PROJECTS_WEIGHT
        certificate_score = 0.0

    total = project_score + certificate_score

    return assessed(
        total / PROJECTS_WEIGHT * 100,
        PROJECTS_WEIGHT,
        project_score=round(project_score, 2),
        certificate_score=round(certificate_score, 2)
    )


# ==========================================
# 5. KEYWORDS & RESPONSIBILITIES (10 POINTS)
# ==========================================

def calculate_keywords_score(resume_keywords, job_keywords):

    resume_keywords = normalize_items(resume_keywords)
    job_keywords = normalize_items(job_keywords)

    if not job_keywords:
        return not_assessed(matched_keywords=[], missing_keywords=[])

    matched = {
        keyword
        for keyword in job_keywords
        if phrase_in_resume(keyword, resume_keywords)
    }

    return assessed(
        len(matched) / len(job_keywords) * 100,
        KEYWORDS_WEIGHT,
        matched_keywords=sorted(matched),
        missing_keywords=sorted(job_keywords - matched)
    )


# ==========================================
# 6. FINAL SCORE CALCULATION
# ==========================================

def calculate_final_score(
    resume_skills,
    job_skills,
    resume_experience,
    job_experience,
    resume_education,
    job_education,
    resume_projects,
    resume_certificates,
    resume_keywords,
    job_keywords,
    preferred_skills=None,
    job_certificates=None
):

    categories = {
        "skills": (
            calculate_skills_score(
                resume_skills, job_skills, preferred_skills
            ),
            SKILLS_WEIGHT
        ),
        "experience": (
            calculate_experience_score(resume_experience, job_experience),
            EXPERIENCE_WEIGHT
        ),
        "education": (
            calculate_education_score(resume_education, job_education),
            EDUCATION_WEIGHT
        ),
        "projects": (
            calculate_projects_score(
                resume_projects, resume_certificates, job_certificates
            ),
            PROJECTS_WEIGHT
        ),
        "keywords": (
            calculate_keywords_score(resume_keywords, job_keywords),
            KEYWORDS_WEIGHT
        )
    }

    assessed_weight = sum(
        weight
        for result, weight in categories.values()
        if result["status"] == "assessed"
    )

    earned = sum(
        result["weighted_score"]
        for result, _ in categories.values()
        if result["status"] == "assessed"
    )

    final_score = (
        earned / assessed_weight * TOTAL_WEIGHT
        if assessed_weight
        else 0.0
    )

    return {
        "final_score": round(final_score, 2),
        "maximum_score": TOTAL_WEIGHT,
        "assessed_weight": assessed_weight,
        "assessment_coverage": round(
            assessed_weight / TOTAL_WEIGHT * 100, 2
        ),
        **{
            f"{name}_score": result["weighted_score"]
            for name, (result, _) in categories.items()
        },
        "category_details": {
            name: result
            for name, (result, _) in categories.items()
        }
    }