import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Literal

from hoopshelf.search.folding import fold_text, normalize_text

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
_INDEX_COLUMNS = (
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
    "hoopshelf_fold(" + " || char(10) || ".join(f"coalesce({c}, '')" for c in _INDEX_COLUMNS) + ")"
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
    return {pattern_id: _find_match(conn, terms, pattern_id) for pattern_id in pattern_ids}


def _find_match(conn: sqlite3.Connection, terms: list[str], pattern_id: int) -> SearchMatch | None:
    row = conn.execute("SELECT * FROM pattern_search WHERE rowid = ?", (pattern_id,)).fetchone()
    if row is None:
        return None
    folded_title = fold_text(row["title"])
    if all(term in folded_title for term in terms):
        return None
    fields = [*_NAME_COLUMNS, *_TEXT_COLUMNS]
    for requires_every_term in (True, False):
        for column, search_field in fields:
            text = row[column]
            if requires_every_term and not _contains_every(text, terms):
                continue
            hit = _hit_in(text, terms, search_field in _NAME_SEARCH_FIELDS)
            if hit is not None:
                return SearchMatch(search_field, hit)
    return None


def _hit_in(text: str, terms: list[str], is_name_list: bool) -> str | None:
    if not is_name_list:
        return _snippet(text, terms)
    best_line, best_count = None, 0
    for line in text.split("\n"):
        folded = fold_text(line)
        count = sum(term in folded for term in terms)
        if count > best_count:
            best_line, best_count = line, count
    return best_line


def _contains_every(text: str, terms: list[str]) -> bool:
    folded = fold_text(text)
    return all(term in folded for term in terms)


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
