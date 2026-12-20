from typing import Any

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


class ErrorBody(BaseModel):
    code: str
    params: dict[str, Any]


class ErrorOut(BaseModel):
    error: ErrorBody


ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    422: {"model": ErrorOut},
    "4XX": {"model": ErrorOut},
    "5XX": {"model": ErrorOut},
}
