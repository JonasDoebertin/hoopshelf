import re
import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Literal

from hoopshelf.search.folding import IncrementalFold, fold_text, normalize_text, raw_span

MIN_TRIGRAM_LENGTH = 3
SNIPPET_LEAD = 20
SNIPPET_LENGTH = 80
_WHITESPACE = re.compile(r"\s")

SearchField = Literal["design", "tag", "category", "notes", "design_comment", "pdf", "docx"]


@dataclass(frozen=True)
class SearchMatch:
    field: SearchField
    text: str


@dataclass(frozen=True)
class SearchQuery:
    match_expression: str | None
    short_terms: tuple[str, ...]
    long_terms: tuple[str, ...] = field(default=(), compare=False)

    @property
    def terms(self) -> tuple[str, ...]:
        return (*self.long_terms, *self.short_terms)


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
_NAME_SEARCH_FIELDS = {search_field for _, search_field in _NAME_COLUMNS}
INDEX_COLUMNS = (
    "title",
    "category",
    "tags",
    "design_names",
    "notes",
    "design_comments",
    "pdf_text",
    "docx_text",
)
_ALL_COLUMNS_FOLDED = (
    "hoopshelf_fold(" + " || char(10) || ".join(f"coalesce({c}, '')" for c in INDEX_COLUMNS) + ")"
)


def _words(text: str) -> list[str]:
    """The runs of letters and digits, so `HB_eiche_100` gives `HB`, `eiche` and `100`."""
    return "".join(c if c.isalnum() else " " for c in normalize_text(text)).split()


def build_search_query(text: str) -> SearchQuery | None:
    words = _words(text)
    if not words:
        return None
    long_words = [word for word in words if len(word) >= MIN_TRIGRAM_LENGTH]
    short_words = tuple(word for word in words if len(word) < MIN_TRIGRAM_LENGTH)
    expression = " AND ".join(f'"{word}"' for word in long_words) or None
    return SearchQuery(expression, short_words, tuple(long_words))


def search_filter(query: SearchQuery) -> tuple[str, list[str]]:
    """A WHERE fragment over `pattern_search` and its parameters, for AND-ing into a listing query.

    Short terms use `hoopshelf_fold`, registered by `db.connection.connect`, so they fold like the index.
    """
    conditions: list[str] = []
    parameters: list[str] = []
    if query.match_expression:
        conditions.append("pattern_search MATCH ?")
        parameters.append(query.match_expression)
    for term in query.short_terms:
        conditions.append(f"instr({_ALL_COLUMNS_FOLDED}, ?) > 0")
        parameters.append(fold_text(term))
    return " AND ".join(conditions), parameters


def find_matches(
    conn: sqlite3.Connection, query: SearchQuery, pattern_ids: Sequence[int]
) -> dict[int, SearchMatch | None]:
    terms = [fold_text(term) for term in query.terms]
    placeholders = ", ".join("?" * len(pattern_ids))
    rows = {
        row["rowid"]: row
        for row in conn.execute(
            f"SELECT rowid, * FROM pattern_search WHERE rowid IN ({placeholders})", pattern_ids
        )
    }
    return {
        pattern_id: _find_match(conn, pattern_id, rows.get(pattern_id), terms)
        for pattern_id in pattern_ids
    }


def _find_match(
    conn: sqlite3.Connection, pattern_id: int, row: sqlite3.Row | None, terms: list[str]
) -> SearchMatch | None:
    if row is None:
        return None
    folded_title = fold_text(row["title"] or "")
    if all(term in folded_title for term in terms):
        return None
    columns = [
        (IncrementalFold(row[column] or ""), column, search_field)
        for column, search_field in (*_NAME_COLUMNS, *_TEXT_COLUMNS)
    ]
    for holds in (all, any):
        for folded, column, search_field in columns:
            if holds(folded.find(term) is not None for term in terms):
                original = _original_text(conn, pattern_id, column, folded.text)
                return SearchMatch(search_field, _match_text(folded, original, search_field, terms))
    return None


def _original_text(
    conn: sqlite3.Connection, pattern_id: int, column: str, indexed_text: str
) -> str:
    """The column's text before normalizing, so the match line keeps `…` and `½` as written.
    An index row that is out of step with its pattern falls back to the indexed text."""
    from hoopshelf.search.index import (
        indexed_text as source_text,
    )  # the index imports db.patterns, which imports this module

    original = source_text(conn, pattern_id, column)
    if original is None or normalize_text(original) != indexed_text:
        return indexed_text
    return original


def _match_text(
    folded: IncrementalFold, original: str, search_field: SearchField, terms: list[str]
) -> str:
    if search_field in _NAME_SEARCH_FIELDS:
        return _line_with_most_terms(folded.text, original, terms)
    position, term = min(
        (position, term) for term in terms if (position := folded.find(term)) is not None
    )
    start, end = folded.original_span(position, len(term))
    written = written_hit(original, start, end, term)
    if written is None:
        return _snippet(folded.text, start, end)
    return _snippet(original, *written)


def written_hit(original: str, start: int, end: int, term: str) -> tuple[int, int] | None:
    """Where the hit at `start` to `end` of the normalized text lies in the text as written, None
    when the characters found there do not hold the term, as when jamo compose into a syllable."""
    written_start, written_end = raw_span(original, start, end)
    if term in fold_text(normalize_text(original[written_start:written_end])):
        return written_start, written_end
    return None


def _line_with_most_terms(text: str, original: str, terms: list[str]) -> str:
    lines = text.split("\n")
    counts = [sum(term in fold_text(line) for term in terms) for line in lines]
    original_lines = original.split("\n")
    best = counts.index(max(counts))
    return (original_lines if len(original_lines) == len(lines) else lines)[best]


def _snippet(text: str, hit_start: int, hit_end: int) -> str:
    """At most SNIPPET_LEAD characters before the hit and SNIPPET_LENGTH in all, cut at the
    nearest word boundary inside those limits, else in the middle of the word."""
    start = max(hit_start - SNIPPET_LEAD, 0)
    if start > 0 and (space := _WHITESPACE.search(text, start - 1, hit_start)):
        start = space.end()
    end = max(start + SNIPPET_LENGTH, hit_end)
    if end < len(text) and not text[end].isspace():
        spaces = list(_WHITESPACE.finditer(text, hit_end, end))
        end = spaces[-1].start() if spaces else end
    end = min(end, len(text))
    prefix = "…" if text[:start].strip() else ""
    suffix = "…" if text[end:].strip() else ""
    return f"{prefix}{' '.join(text[start:end].split())}{suffix}"
