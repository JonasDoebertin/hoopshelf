import json
import sqlite3
from pathlib import PurePosixPath

from hoopshelf.db.patterns import list_designs, list_files
from hoopshelf.search.folding import normalize_text
from hoopshelf.search.query import INDEX_COLUMNS

_DOCUMENT_TEXT_COLUMNS = {".pdf": "pdf_text", ".docx": "docx_text"}
_PATTERN_COLUMNS = ("title", "category", "notes")

SEARCH_INDEX_VERSION = 2
"""Raised whenever the text written into the index changes; 2 normalizes compatibility forms."""
_INDEX_VERSION_KEY = "search_index_version"


def reindex_pattern(conn: sqlite3.Connection, pattern_id: int) -> None:
    remove_from_index(conn, pattern_id)
    texts = indexed_texts(conn, pattern_id)
    if texts is None:
        return
    conn.execute(
        "INSERT INTO pattern_search (rowid, title, category, tags, design_names, notes,"
        " design_comments, pdf_text, docx_text) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (pattern_id, *(normalize_text(texts[column]) for column in INDEX_COLUMNS)),
    )


def indexed_texts(conn: sqlite3.Connection, pattern_id: int) -> dict[str, str] | None:
    """The text of each index column as the source tables hold it, before normalizing."""
    texts = {column: indexed_text(conn, pattern_id, column) for column in INDEX_COLUMNS}
    return None if texts["title"] is None else texts  # type: ignore[return-value]


def indexed_text(conn: sqlite3.Connection, pattern_id: int, column: str) -> str | None:
    """The text of one index column as the source tables hold it, None without the pattern."""
    if column in _PATTERN_COLUMNS:
        pattern = conn.execute(
            "SELECT patterns.title, patterns.notes, categories.name AS category FROM patterns"
            " LEFT JOIN categories ON categories.id = patterns.category_id"
            " WHERE patterns.id = ?",
            (pattern_id,),
        ).fetchone()
        return None if pattern is None else pattern[column] or ""
    if column == "tags":
        return _lines(_tag_names(conn, pattern_id))
    if column == "design_names":
        return _lines(design["name"] for design in list_designs(conn, pattern_id))
    if column == "design_comments":
        return _lines(design["comment"] for design in list_designs(conn, pattern_id))
    return _document_text(conn, pattern_id, column)


def rebuild_outdated_search_index(conn: sqlite3.Connection) -> bool:
    """Rebuild every index row once when they were written by an older index version."""
    stored = conn.execute(
        "SELECT value FROM settings WHERE key = ?", (_INDEX_VERSION_KEY,)
    ).fetchone()
    if stored is not None and json.loads(stored["value"]) >= SEARCH_INDEX_VERSION:
        return False
    conn.execute("DELETE FROM pattern_search")
    for row in conn.execute("SELECT id FROM patterns").fetchall():
        reindex_pattern(conn, row["id"])
    conn.execute(
        "INSERT INTO settings (key, value) VALUES (?, ?)"
        " ON CONFLICT (key) DO UPDATE SET value = excluded.value",
        (_INDEX_VERSION_KEY, json.dumps(SEARCH_INDEX_VERSION)),
    )
    return True


def remove_from_index(conn: sqlite3.Connection, pattern_id: int) -> None:
    conn.execute("DELETE FROM pattern_search WHERE rowid = ?", (pattern_id,))


def _tag_names(conn: sqlite3.Connection, pattern_id: int) -> list[str]:
    rows = conn.execute(
        "SELECT tags.name FROM pattern_tags JOIN tags ON tags.id = pattern_tags.tag_id"
        " WHERE pattern_tags.pattern_id = ? ORDER BY tags.name",
        (pattern_id,),
    ).fetchall()
    return [row["name"] for row in rows]


def _document_text(conn: sqlite3.Connection, pattern_id: int, column: str) -> str:
    return _lines(
        file["extracted_text"]
        for file in list_files(conn, pattern_id)
        if file["kind"] == "instruction"
        and _DOCUMENT_TEXT_COLUMNS.get(PurePosixPath(file["name"]).suffix.lower()) == column
    )


def _lines(values) -> str:
    return "\n".join(value for value in values if value)
