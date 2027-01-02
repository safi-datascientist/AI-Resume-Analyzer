from typing import Optional
from pydantic import BaseModel, Field, ConfigDict


class UserInput(BaseModel):
    """Resume facts. Unknown facts remain None or empty."""

    model_config = ConfigDict(extra="ignore")

    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    linkedin: Optional[str] = None
    github: Optional[str] = None
    portfolio: Optional[str] = None

    skills: list[str] = Field(default_factory=list)
    experience: list[str] = Field(default_factory=list)
    education: list[str] = Field(default_factory=list)
    projects: list[str] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)

    # Extract only if explicitly present in the resume.
    gpa: Optional[float] = None
    graduation_year: Optional[int] = None
    candidate_is_fresh_graduate: Optional[bool] = None

    languages: Optional[list[str]] = None
    hobbies: Optional[list[str]] = None
