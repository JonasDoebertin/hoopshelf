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


class ErrorOut(BaseModel):
    error: ErrorBody


ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    422: {"model": ErrorOut},
    "4XX": {"model": ErrorOut},
    "5XX": {"model": ErrorOut},
}
