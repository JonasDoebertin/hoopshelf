import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Literal

from hoopshelf.ingest.grouping import natural_sort_key

_ZIP_EXTENSION = re.compile(r"\.zip$", re.IGNORECASE)
_BROWSER_COPY_COUNTER = re.compile(r"\s*\(\d{1,2}\)$")
_WORD_SEPARATORS = re.compile(r"[_\-+.\s]+")
_EDGE_DOTS_AND_SPACES = re.compile(r"^[\s.]+|[\s.]+$")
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
        return _EDGE_DOTS_AND_SPACES.sub("", raw_name) or _FALLBACK_TITLE
    if words == words.lower():
        return " ".join(_capitalized(word) for word in words.split(" "))
    return words


def _capitalized(word: str) -> str:
    first = word[0].upper()
    return (first if len(first) == 1 else word[0]) + word[1:]


def pdfs_in_title_order(paths: Iterable[PurePosixPath]) -> list[PurePosixPath]:
    """PDFs in the order their headings are tried as title: folder depth, then name."""
    return sorted(
        (path for path in paths if path.suffix.lower() == ".pdf"),
        key=lambda path: (len(path.parent.parts), natural_sort_key(path.name), path.as_posix()),
    )


def suggest_title(zip_name: str, pdf_headings: Sequence[str | None]) -> TitleSuggestion:
    for heading in pdf_headings:
        if heading:
            return TitleSuggestion(title=heading, source="pdf_heading", detail=heading)
    return TitleSuggestion(title=clean_zip_name(zip_name), source="zip_name", detail=zip_name)
