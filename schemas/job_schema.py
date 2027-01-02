from typing import Optional
from pydantic import BaseModel, Field, ConfigDict


class JobSchema(BaseModel):
    """Structured, evidence-preserving job requirements."""

    model_config = ConfigDict(extra="ignore")

    job_title: Optional[str] = None
    company_name: Optional[str] = None
    job_location: Optional[str] = None
    work_arrangement: Optional[str] = None

    # A string containing "or" is one alternative requirement group.
    # Example: "Java or .NET or JavaScript or HTML/CSS".
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)

    required_experience_years: Optional[float] = None

    required_education: list[str] = Field(default_factory=list)
    required_education_field: Optional[str] = None
    minimum_gpa: Optional[float] = None

    responsibilities: list[str] = Field(default_factory=list)

    required_certifications: list[str] = Field(default_factory=list)
    preferred_certifications: list[str] = Field(default_factory=list)

    # Keep eligibility separate from technical scoring.
    fresh_graduate_required: Optional[bool] = None
    # Only populate this if the employer explicitly gives a time window.
    fresh_graduate_max_years_since_graduation: Optional[float] = None
