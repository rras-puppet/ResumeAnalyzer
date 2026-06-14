from pydantic import BaseModel, Field, field_validator, model_validator
from typing import Optional


class ResumeUploadResponse(BaseModel):
    resume_id: int
    filename: str
    status: str = "processing"


class AnalysisResultResponse(BaseModel):
    resume_id: int
    filename: str
    name: Optional[str] = None
    title: Optional[str] = None
    years_of_experience: Optional[str] = None
    skills: list[str] = Field(default_factory=list)
    work_experience: list[dict] = Field(default_factory=list)
    projects: list[dict] = Field(default_factory=list)
    education: Optional[str] = None
    key_strengths: list[str] = Field(default_factory=list)
    potential_gaps: list[str] = Field(default_factory=list)


class QuestionItem(BaseModel):
    question_text: str
    category: str
    difficulty: str
    topic_area: Optional[str] = None
    answer_text: str = ""


class ResumeResultResponse(BaseModel):
    resume_id: int
    filename: str
    analysis: AnalysisResultResponse
    questions: list[QuestionItem]
    created_at: str


class ErrorResponse(BaseModel):
    detail: str


# --- Structured output models for LLM binding ---


class WorkExperience(BaseModel):
    company: str = ""
    role: str = ""
    duration: str = ""
    key_responsibilities: list[str] = Field(default_factory=list)
    tech_stack: list[str] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def normalize_fields(cls, data):
        if isinstance(data, dict):
            if "position" in data and "role" not in data:
                data["role"] = data.pop("position")
            if "responsibilities" in data and "key_responsibilities" not in data:
                data["key_responsibilities"] = data.pop("responsibilities")
        return data


class Project(BaseModel):
    name: str = ""
    description: str = ""
    tech_stack: list[str] = Field(default_factory=list)


class ResumeAnalysis(BaseModel):
    name: str = ""
    title: str = ""
    years_of_experience: str = ""
    skills: list[str] = Field(default_factory=list)
    work_experience: list[WorkExperience] = Field(default_factory=list)
    projects: list[Project] = Field(default_factory=list)
    education: str = ""
    key_strengths: list[str] = Field(default_factory=list)
    potential_gaps: list[str] = Field(default_factory=list)
    jd_match_score: Optional[int] = None
    match_highlights: list[str] = Field(default_factory=list)
    match_gaps: list[str] = Field(default_factory=list)
    hiring_recommendation: str = ""

    @field_validator("education", mode="before")
    @classmethod
    def coerce_education(cls, v):
        if isinstance(v, list):
            parts = []
            for item in v:
                if isinstance(item, dict):
                    school = item.get("school", "")
                    degree = item.get("degree", "")
                    major = item.get("major", "")
                    s = school or ""
                    if degree:
                        s += " " + degree
                    if major:
                        s += " " + major
                    parts.append(s.strip())
            return "\uff1b".join(parts) if parts else ""
        return v
    jd_match_score: Optional[int] = None
    match_highlights: list[str] = Field(default_factory=list)
    match_gaps: list[str] = Field(default_factory=list)
    hiring_recommendation: str = ""
    status: str = ""
    progress_message: str = ""


class InterviewQuestion(BaseModel):
    question_text: str
    category: str
    difficulty: str = "medium"
    topic_area: str = ""
    answer_text: str = ""


class InterviewQuestions(BaseModel):
    questions: list[InterviewQuestion] = Field(default_factory=list)
