import sqlite3
import unicodedata
from collections.abc import Sequence

from hoopshelf.search.folding import fold_text
from hoopshelf.search.index import reindex_pattern

DEFAULT_TAG_SUGGESTION_LIMIT = 20
TAG_NAME_MAX_LENGTH = 50


class CategoryNotFound(Exception):
    pass


class CategoryNameTaken(Exception):
    pass


def normalize_name(name: str) -> str:
    return " ".join(unicodedata.normalize("NFC", name).split())


def _sort_key(name: str) -> tuple[str, str]:
    return fold_text(name), name.casefold()


def _same_name(left: str, right: str) -> bool:
    return left.casefold() == right.casefold()


def list_categories(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    rows = conn.execute(
        "SELECT categories.id, categories.name,"
        " (SELECT COUNT(*) FROM patterns WHERE patterns.category_id = categories.id)"
        " AS pattern_count FROM categories"
    ).fetchall()
    return sorted(rows, key=lambda row: _sort_key(row["name"]))


def get_category(conn: sqlite3.Connection, category_id: int) -> sqlite3.Row | None:
    return next((row for row in list_categories(conn) if row["id"] == category_id), None)


def _find_category_id(conn: sqlite3.Connection, name: str, *, excluding: int | None = None):
    for row in conn.execute("SELECT id, name FROM categories"):
        if row["id"] != excluding and _same_name(row["name"], name):
            return row["id"]
    return None


def get_or_create_category(conn: sqlite3.Connection, name: str) -> tuple[int, bool]:
    name = normalize_name(name)
    existing_id = _find_category_id(conn, name)
    if existing_id is not None:
        return existing_id, False
    return conn.execute("INSERT INTO categories (name) VALUES (?)", (name,)).lastrowid, True


def _pattern_ids_in_category(conn: sqlite3.Connection, category_id: int) -> list[int]:
    return [
        row["id"]
        for row in conn.execute("SELECT id FROM patterns WHERE category_id = ?", (category_id,))
    ]


def rename_category(conn: sqlite3.Connection, category_id: int, name: str) -> None:
    name = normalize_name(name)
    if conn.execute("SELECT 1 FROM categories WHERE id = ?", (category_id,)).fetchone() is None:
        raise CategoryNotFound(category_id)
    if _find_category_id(conn, name, excluding=category_id) is not None:
        raise CategoryNameTaken(name)
    conn.execute("UPDATE categories SET name = ? WHERE id = ?", (name, category_id))
    for pattern_id in _pattern_ids_in_category(conn, category_id):
        reindex_pattern(conn, pattern_id)


def delete_category(conn: sqlite3.Connection, category_id: int) -> None:
    if conn.execute("SELECT 1 FROM categories WHERE id = ?", (category_id,)).fetchone() is None:
        raise CategoryNotFound(category_id)
    pattern_ids = _pattern_ids_in_category(conn, category_id)
    conn.execute("DELETE FROM categories WHERE id = ?", (category_id,))
    for pattern_id in pattern_ids:
        reindex_pattern(conn, pattern_id)


def delete_category_if_unused(conn: sqlite3.Connection, category_id: int) -> None:
    conn.execute(
        "DELETE FROM categories WHERE id = ?"
        " AND NOT EXISTS (SELECT 1 FROM patterns WHERE category_id = categories.id)",
        (category_id,),
    )


def list_pattern_tag_names(conn: sqlite3.Connection, pattern_id: int) -> list[str]:
    rows = conn.execute(
        "SELECT tags.name FROM pattern_tags JOIN tags ON tags.id = pattern_tags.tag_id"
        " WHERE pattern_tags.pattern_id = ?",
        (pattern_id,),
    )
    return [row["name"] for row in rows]


def list_tag_names(conn: sqlite3.Connection) -> list[str]:
    names = [row["name"] for row in conn.execute("SELECT name FROM tags")]
    return sorted(names, key=_sort_key)


def set_pattern_tags(conn: sqlite3.Connection, pattern_id: int, names: Sequence[str]) -> None:
    conn.execute("DELETE FROM pattern_tags WHERE pattern_id = ?", (pattern_id,))
    tag_ids: dict[str, int] = {}
    for name in map(normalize_name, names):
        if len(name) > TAG_NAME_MAX_LENGTH:
            raise ValueError(f"Tag name longer than {TAG_NAME_MAX_LENGTH} characters")
        if name and name.casefold() not in tag_ids:
            tag_ids[name.casefold()] = _get_or_create_tag(conn, name)
    conn.executemany(
        "INSERT INTO pattern_tags (pattern_id, tag_id) VALUES (?, ?)",
        [(pattern_id, tag_id) for tag_id in tag_ids.values()],
    )
    delete_unused_tags(conn)
    reindex_pattern(conn, pattern_id)


def find_tag_id(conn: sqlite3.Connection, name: str) -> int | None:
    """The tag with this name, by the same rule that keeps tag names unique."""
    name = normalize_name(name)
    for row in conn.execute("SELECT id, name FROM tags"):
        if _same_name(row["name"], name):
            return row["id"]
    return None


def _get_or_create_tag(conn: sqlite3.Connection, name: str) -> int:
    existing_id = find_tag_id(conn, name)
    if existing_id is not None:
        return existing_id
    return conn.execute("INSERT INTO tags (name) VALUES (?)", (name,)).lastrowid


def delete_unused_tags(conn: sqlite3.Connection) -> None:
    conn.execute("DELETE FROM tags WHERE id NOT IN (SELECT tag_id FROM pattern_tags)")


def suggest_tags(
    conn: sqlite3.Connection, prefix: str, limit: int = DEFAULT_TAG_SUGGESTION_LIMIT
) -> list[sqlite3.Row]:
    prefix = normalize_name(prefix).casefold()
    rows = conn.execute(
        "SELECT tags.name, COUNT(pattern_tags.pattern_id) AS pattern_count FROM tags"
        " LEFT JOIN pattern_tags ON pattern_tags.tag_id = tags.id GROUP BY tags.id"
    ).fetchall()
    matching = [row for row in rows if row["name"].casefold().startswith(prefix)]
    matching.sort(key=lambda row: (-row["pattern_count"], row["name"].casefold(), row["name"]))
    return matching[:limit]
