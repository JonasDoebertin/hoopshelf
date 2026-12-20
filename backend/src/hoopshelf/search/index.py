import sqlite3
from pathlib import PurePosixPath

from hoopshelf.db.patterns import list_designs, list_files

_DOCUMENT_TEXT_COLUMNS = {".pdf": "pdf_text", ".docx": "docx_text"}


def reindex_pattern(conn: sqlite3.Connection, pattern_id: int) -> None:
    remove_from_index(conn, pattern_id)
    pattern = conn.execute(
        "SELECT patterns.title, patterns.notes, categories.name AS category FROM patterns"
        " LEFT JOIN categories ON categories.id = patterns.category_id WHERE patterns.id = ?",
        (pattern_id,),
    ).fetchone()
    if pattern is None:
        return
    designs = list_designs(conn, pattern_id)
    conn.execute(
        "INSERT INTO pattern_search (rowid, title, category, tags, design_names, notes,"
        " design_comments, pdf_text, docx_text) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            pattern_id,
            pattern["title"],
            pattern["category"] or "",
            _lines(_tag_names(conn, pattern_id)),
            _lines(design["name"] for design in designs),
            pattern["notes"],
            _lines(design["comment"] for design in designs),
            *_document_texts(conn, pattern_id),
        ),
    )


def remove_from_index(conn: sqlite3.Connection, pattern_id: int) -> None:
    conn.execute("DELETE FROM pattern_search WHERE rowid = ?", (pattern_id,))


def _tag_names(conn: sqlite3.Connection, pattern_id: int) -> list[str]:
    rows = conn.execute(
        "SELECT tags.name FROM pattern_tags JOIN tags ON tags.id = pattern_tags.tag_id"
        " WHERE pattern_tags.pattern_id = ? ORDER BY tags.name",
        (pattern_id,),
    ).fetchall()
    return [row["name"] for row in rows]


def _document_texts(conn: sqlite3.Connection, pattern_id: int) -> tuple[str, str]:
    texts: dict[str, list[str]] = {column: [] for column in _DOCUMENT_TEXT_COLUMNS.values()}
    for file in list_files(conn, pattern_id):
        column = _DOCUMENT_TEXT_COLUMNS.get(PurePosixPath(file["name"]).suffix.lower())
        if file["kind"] == "instruction" and column and file["extracted_text"]:
            texts[column].append(file["extracted_text"])
    return _lines(texts["pdf_text"]), _lines(texts["docx_text"])


def _lines(values) -> str:
    return "\n".join(value for value in values if value)
