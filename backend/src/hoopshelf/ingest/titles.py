import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

_ZIP_EXTENSION = re.compile(r"\.zip$", re.IGNORECASE)
_BROWSER_COPY_COUNTER = re.compile(r"\s*\(\d+\)$")
_WORD_SEPARATORS = re.compile(r"[_\-+.\s]+")
_FALLBACK_TITLE = "Pattern"


@dataclass(frozen=True)
class TitleSuggestion:
    title: str
    source: Literal["pdf_heading", "zip_name"]
    detail: str


def clean_zip_name(zip_name: str) -> str:
    raw_name = _ZIP_EXTENSION.sub("", zip_name)
    without_counter = _BROWSER_COPY_COUNTER.sub("", raw_name)
    words = _WORD_SEPARATORS.sub(" ", without_counter).strip()
    if not words:
        return raw_name or _FALLBACK_TITLE
    if words == words.lower():
        return " ".join(word[0].upper() + word[1:] for word in words.split(" "))
    return words


def suggest_title(zip_name: str, pdf_headings: Sequence[str | None]) -> TitleSuggestion:
    for heading in pdf_headings:
        if heading:
            return TitleSuggestion(title=heading, source="pdf_heading", detail=heading)
    return TitleSuggestion(title=clean_zip_name(zip_name), source="zip_name", detail=zip_name)
