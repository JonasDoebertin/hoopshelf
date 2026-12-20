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
