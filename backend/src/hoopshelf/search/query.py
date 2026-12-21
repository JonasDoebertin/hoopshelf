import re
import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from hoopshelf.search.folding import fold_text

MIN_TRIGRAM_LENGTH = 3
SNIPPET_RADIUS = 40

SearchField = Literal["design", "tag", "category", "notes", "design_comment", "pdf", "docx"]


@dataclass(frozen=True)
class SearchMatch:
    field: SearchField
    text: str


@dataclass(frozen=True)
class SearchQuery:
    match_expression: str | None
    short_terms: tuple[str, ...]


_NAME_COLUMNS: tuple[tuple[str, SearchField], ...] = (
    ("design_names", "design"),
    ("tags", "tag"),
    ("category", "category"),
)
_TEXT_COLUMNS: tuple[tuple[str, SearchField], ...] = (
    ("notes", "notes"),
    ("design_comments", "design_comment"),
    ("pdf_text", "pdf"),
    ("docx_text", "docx"),
)
_QUOTED_TERM = re.compile(r'"([^"]*)"')


def build_search_query(text: str) -> SearchQuery | None:
    words = ["".join(c for c in word if c.isalnum()) for word in text.split()]
    words = [word for word in words if word]
    long_words = [word for word in words if len(word) >= MIN_TRIGRAM_LENGTH]
    short_words = tuple(word for word in words if len(word) < MIN_TRIGRAM_LENGTH)
    if not words:
        return None
    expression = " AND ".join(f'"{word}"' for word in long_words) or None
    return SearchQuery(expression, short_words)


def find_matches(
    conn: sqlite3.Connection, query: SearchQuery, pattern_ids: Sequence[int]
) -> dict[int, SearchMatch | None]:
    terms = [fold_text(term) for term in _terms(query)]
    return {pattern_id: _find_match(conn, terms, pattern_id) for pattern_id in pattern_ids}


def _terms(query: SearchQuery) -> list[str]:
    quoted = _QUOTED_TERM.findall(query.match_expression or "")
    return [*quoted, *query.short_terms]


def _find_match(conn: sqlite3.Connection, terms: list[str], pattern_id: int) -> SearchMatch | None:
    row = conn.execute("SELECT * FROM pattern_search WHERE rowid = ?", (pattern_id,)).fetchone()
    if row is None:
        return None
    folded_title = fold_text(row["title"])
    if all(term in folded_title for term in terms):
        return None
    for column, field in _NAME_COLUMNS:
        for line in row[column].split("\n"):
            if _contains_any(line, terms):
                return SearchMatch(field, line)
    for column, field in _TEXT_COLUMNS:
        snippet = _snippet(row[column], terms)
        if snippet is not None:
            return SearchMatch(field, snippet)
    return None


def _contains_any(text: str, terms: list[str]) -> bool:
    folded = fold_text(text)
    return any(term in folded for term in terms)


def _snippet(text: str, terms: list[str]) -> str | None:
    flat = " ".join(text.split())
    folded, origins = _fold_with_origins(flat)
    hits = [(folded.find(term), term) for term in terms if term in folded]
    if not hits:
        return None
    position, term = min(hits)
    hit_start = origins[position]
    hit_end = origins[position + len(term) - 1] + 1
    start = flat.rfind(" ", 0, max(hit_start - SNIPPET_RADIUS, 0) + 1) + 1
    end = flat.find(" ", hit_end + SNIPPET_RADIUS)
    end = len(flat) if end == -1 else end
    prefix = "…" if start > 0 else ""
    suffix = "…" if end < len(flat) else ""
    return f"{prefix}{flat[start:end]}{suffix}"


def _fold_with_origins(text: str) -> tuple[str, list[int]]:
    folded: list[str] = []
    origins: list[int] = []
    for index, char in enumerate(text):
        piece = fold_text(char)
        folded.append(piece)
        origins.extend([index] * len(piece))
    return "".join(folded), origins
