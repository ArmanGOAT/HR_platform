"""Response shapes of the API (docs/API.md). FastAPI uses them to validate output and to build /docs."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class ApiErrorBody(BaseModel):
    code: str
    message: str


class Resume(BaseModel):
    id: str
    source: str
    status: str
    error: str | None
    language: str | None
    supported: bool
    ocr_used: bool | None
    pages: int | None
    title: str | None
    skills: list[str]
    experience_years: float | None
    uploaded_at: datetime
    processed_at: datetime | None


class Chunk(BaseModel):
    id: str
    section: str
    text: str


class ResumeDetail(Resume):
    text: str             # all chunks joined; empty until the resume is processed
    chunks: list[Chunk]


class ResumeList(BaseModel):
    total: int
    items: list[Resume]


class UploadItem(BaseModel):
    """One result per uploaded file, in the same order as the files. Either id/status or error is set."""
    id: str | None = None
    status: str | None = None
    duplicate: bool | None = None
    error: ApiErrorBody | None = None


class UploadResponse(BaseModel):
    items: list[UploadItem]


class Health(BaseModel):
    status: str
    version: str
    services: dict[str, str]


class FeedbackIn(BaseModel):
    search_id: str = Field(min_length=1, max_length=64)
    resume_id: str = Field(pattern=r"^[0-9a-f]{64}$")
    label: Literal["relevant", "not_relevant"]
