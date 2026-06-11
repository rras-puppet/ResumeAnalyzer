from pydantic import BaseModel, Field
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
