from typing import Any, Literal

from pydantic import BaseModel


class SessionOut(BaseModel):
    password_required: bool
    signed_in: bool
    language: str
    version: str


class LibrarySummary(BaseModel):
    pattern_count: int
    design_count: int
    to_review_count: int


class CategoryRef(BaseModel):
    id: int
    name: str


class CoverOut(BaseModel):
    id: int
    kind: Literal["photo", "stitch"]
    thumb_url: str


class PatternMatch(BaseModel):
    field: str
    text: str


class PatternSummary(BaseModel):
    id: int
    title: str
    status: Literal["to_review", "saved"]
    category: CategoryRef | None
    tags: list[str]
    design_count: int
    cover: CoverOut | None
    formats: list[str]
    preferred_format: str
    has_preferred_format: bool
    created_at: str
    match: PatternMatch | None


class PatternList(BaseModel):
    items: list[PatternSummary]
    total: int


class ErrorBody(BaseModel):
    code: str
    params: dict[str, Any]


StepKey = Literal[
    "uploading",
    "unpacking",
    "reading_designs",
    "checking_duplicates",
    "drawing_previews",
    "ai_suggestions",
]


class JobStepOut(BaseModel):
    key: StepKey
    state: Literal["pending", "active", "done", "skipped", "failed"]
    detail: dict[str, Any]


class JobResult(BaseModel):
    title: str
    design_count: int
    format_count: int
    has_duplicate_files: bool


class JobOut(BaseModel):
    id: str
    kind: Literal["ingest", "ai_suggest"]
    state: Literal["queued", "running", "done", "failed"]
    filename: str | None
    size_bytes: int | None
    steps: list[JobStepOut]
    pattern_id: int | None
    result: JobResult | None
    error: ErrorBody | None


class UploadAccepted(BaseModel):
    outcome: Literal["accepted"]
    job: JobOut


class UploadDuplicate(BaseModel):
    outcome: Literal["duplicate_zip"]
    existing: PatternSummary


class UploadList(BaseModel):
    jobs: list[JobOut]


class ErrorOut(BaseModel):
    error: ErrorBody


ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    422: {"model": ErrorOut},
    "4XX": {"model": ErrorOut},
    "5XX": {"model": ErrorOut},
}
