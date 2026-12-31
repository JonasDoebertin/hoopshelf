import sqlite3
import unicodedata
from collections.abc import Sequence

from hoopshelf.db.default_categories import DEFAULT_CATEGORIES, DefaultCategory
from hoopshelf.search.folding import fold_text
from hoopshelf.search.index import reindex_pattern

DEFAULT_TAG_SUGGESTION_LIMIT = 20
TAG_NAME_MAX_LENGTH = 50
_DEFAULTS_ADDED_KEY = "default_categories_added"


class CategoryNotFound(Exception):
    pass


class CategoryNameTaken(Exception):
    pass


class TagNotFound(Exception):
    pass


class TagNameTaken(Exception):
    pass


def normalize_name(name: str) -> str:
    return " ".join(unicodedata.normalize("NFC", name).split())


def _sort_key(name: str) -> tuple[str, str]:
    return fold_text(name), name.casefold()


def _same_name(left: str, right: str) -> bool:
    return left.casefold() == right.casefold()


def list_categories(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    rows = conn.execute(
        "SELECT categories.id, categories.name, categories.default_key,"
        " (SELECT COUNT(*) FROM patterns WHERE patterns.category_id = categories.id)"
        " AS pattern_count FROM categories"
    ).fetchall()
    return sorted(rows, key=lambda row: _sort_key(row["name"]))


def get_category(conn: sqlite3.Connection, category_id: int) -> sqlite3.Row | None:
    return next((row for row in list_categories(conn) if row["id"] == category_id), None)


def _find_category(
    conn: sqlite3.Connection, name: str, *, excluding: int | None = None
) -> sqlite3.Row | None:
    """The category with this name; a default is found by its name in any language.

    So nobody can create a category that a language switch would turn into a second one of
    the same name.
    """
    for row in conn.execute("SELECT id, name, default_key FROM categories"):
        if row["id"] != excluding and any(_same_name(known, name) for known in _known_names(row)):
            return row
    return None


def _known_names(category: sqlite3.Row) -> list[str]:
    default = DEFAULT_CATEGORIES.get(category["default_key"])
    return [category["name"], *(default.names.values() if default else ())]


def current_category_name(conn: sqlite3.Connection, name: str) -> str:
    """The name the category goes by now, or the given one if there is no such category."""
    category = _find_category(conn, normalize_name(name))
    return category["name"] if category else name


def add_default_categories_once(conn: sqlite3.Connection, language: str) -> None:
    """Give a library without categories the default ones.

    It happens once per library, so defaults someone deletes stay deleted, and a library that
    came with categories of its own never gets them unasked.
    """
    first_time = conn.execute(
        "INSERT INTO settings (key, value) VALUES (?, 'true') ON CONFLICT DO NOTHING",
        (_DEFAULTS_ADDED_KEY,),
    ).rowcount
    if not first_time or conn.execute("SELECT 1 FROM categories").fetchone():
        return
    add_missing_default_categories(conn, language)


def add_missing_default_categories(conn: sqlite3.Connection, language: str) -> None:
    conn.executemany(
        "INSERT INTO categories (name, default_key) VALUES (?, ?)",
        [(default.name_in(language), default.key) for default in _missing_default_categories(conn)],
    )


def list_missing_default_names(conn: sqlite3.Connection, language: str) -> list[str]:
    names = (default.name_in(language) for default in _missing_default_categories(conn))
    return sorted(names, key=_sort_key)


def _missing_default_categories(conn: sqlite3.Connection) -> list[DefaultCategory]:
    """The defaults without a category; one that someone created under the same name counts."""
    existing = conn.execute("SELECT name, default_key FROM categories").fetchall()
    keys = {row["default_key"] for row in existing}
    taken_names = {row["name"].casefold() for row in existing}
    return [
        default
        for default in DEFAULT_CATEGORIES.values()
        if default.key not in keys
        and taken_names.isdisjoint(name.casefold() for name in default.names.values())
    ]


def translate_default_categories(conn: sqlite3.Connection, language: str) -> None:
    """Name the default categories in this language; one whose name is taken keeps its old name."""
    rows = conn.execute(
        "SELECT id, name, default_key FROM categories WHERE default_key IS NOT NULL"
    ).fetchall()
    for row in rows:
        default = DEFAULT_CATEGORIES.get(row["default_key"])
        if default is None:
            continue
        name = default.name_in(language)
        if name != row["name"] and _find_category(conn, name, excluding=row["id"]) is None:
            conn.execute("UPDATE categories SET name = ? WHERE id = ?", (name, row["id"]))
            _reindex_category(conn, row["id"])


def get_or_create_category(conn: sqlite3.Connection, name: str) -> tuple[int, bool]:
    name = normalize_name(name)
    existing = _find_category(conn, name)
    if existing is not None:
        return existing["id"], False
    return conn.execute("INSERT INTO categories (name) VALUES (?)", (name,)).lastrowid, True


def _pattern_ids_in_category(conn: sqlite3.Connection, category_id: int) -> list[int]:
    return [
        row["id"]
        for row in conn.execute("SELECT id FROM patterns WHERE category_id = ?", (category_id,))
    ]


def _reindex_category(conn: sqlite3.Connection, category_id: int) -> None:
    for pattern_id in _pattern_ids_in_category(conn, category_id):
        reindex_pattern(conn, pattern_id)


def rename_category(conn: sqlite3.Connection, category_id: int, name: str) -> None:
    """Rename a category; a default that gets a new name keeps it in every language."""
    name = normalize_name(name)
    category = conn.execute("SELECT name FROM categories WHERE id = ?", (category_id,)).fetchone()
    if category is None:
        raise CategoryNotFound(category_id)
    if name == category["name"]:
        return
    if _find_category(conn, name, excluding=category_id) is not None:
        raise CategoryNameTaken(name)
    conn.execute(
        "UPDATE categories SET name = ?, default_key = NULL WHERE id = ?", (name, category_id)
    )
    _reindex_category(conn, category_id)


def delete_category(conn: sqlite3.Connection, category_id: int) -> None:
    if conn.execute("SELECT 1 FROM categories WHERE id = ?", (category_id,)).fetchone() is None:
        raise CategoryNotFound(category_id)
    pattern_ids = _pattern_ids_in_category(conn, category_id)
    conn.execute("DELETE FROM categories WHERE id = ?", (category_id,))
    for pattern_id in pattern_ids:
        reindex_pattern(conn, pattern_id)


def delete_category_if_unused(conn: sqlite3.Connection, category_id: int) -> None:
    conn.execute(
        "DELETE FROM categories WHERE id = ? AND default_key IS NULL"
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


def list_tags(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    rows = conn.execute(
        "SELECT tags.id, tags.name, COUNT(pattern_tags.pattern_id) AS pattern_count FROM tags"
        " LEFT JOIN pattern_tags ON pattern_tags.tag_id = tags.id GROUP BY tags.id"
    ).fetchall()
    return sorted(rows, key=lambda row: _sort_key(row["name"]))


def get_tag(conn: sqlite3.Connection, tag_id: int) -> sqlite3.Row | None:
    return next((row for row in list_tags(conn) if row["id"] == tag_id), None)


def _required_tag(conn: sqlite3.Connection, tag_id: int) -> sqlite3.Row:
    tag = conn.execute("SELECT id, name FROM tags WHERE id = ?", (tag_id,)).fetchone()
    if tag is None:
        raise TagNotFound(tag_id)
    return tag


def _pattern_ids_with_tag(conn: sqlite3.Connection, tag_id: int) -> list[int]:
    rows = conn.execute("SELECT pattern_id FROM pattern_tags WHERE tag_id = ?", (tag_id,))
    return [row["pattern_id"] for row in rows]


def rename_tag(conn: sqlite3.Connection, tag_id: int, name: str) -> None:
    """Rename a tag on every pattern; a name another tag has needs `merge_tags` instead."""
    name = normalize_name(name)
    if name == _required_tag(conn, tag_id)["name"]:
        return
    if find_tag_id(conn, name) not in (None, tag_id):
        raise TagNameTaken(name)
    conn.execute("UPDATE tags SET name = ? WHERE id = ?", (name, tag_id))
    for pattern_id in _pattern_ids_with_tag(conn, tag_id):
        reindex_pattern(conn, pattern_id)


def merge_tags(conn: sqlite3.Connection, tag_id: int, into_tag_id: int) -> None:
    """Give the patterns of one tag the other one, which keeps its name, and drop the first."""
    _required_tag(conn, tag_id)
    _required_tag(conn, into_tag_id)
    if tag_id == into_tag_id:
        return
    pattern_ids = _pattern_ids_with_tag(conn, tag_id)
    conn.execute(
        "INSERT INTO pattern_tags (pattern_id, tag_id)"
        " SELECT pattern_id, ? FROM pattern_tags WHERE tag_id = ? ON CONFLICT DO NOTHING",
        (into_tag_id, tag_id),
    )
    _delete_tag_of_patterns(conn, tag_id, pattern_ids)


def delete_tag(conn: sqlite3.Connection, tag_id: int) -> None:
    _required_tag(conn, tag_id)
    _delete_tag_of_patterns(conn, tag_id, _pattern_ids_with_tag(conn, tag_id))


def _delete_tag_of_patterns(
    conn: sqlite3.Connection, tag_id: int, pattern_ids: Sequence[int]
) -> None:
    conn.execute("DELETE FROM pattern_tags WHERE tag_id = ?", (tag_id,))
    conn.execute("DELETE FROM tags WHERE id = ?", (tag_id,))
    for pattern_id in pattern_ids:
        reindex_pattern(conn, pattern_id)


def delete_unused_tags(conn: sqlite3.Connection) -> None:
    conn.execute(
        "DELETE FROM tags"
        " WHERE NOT EXISTS (SELECT 1 FROM pattern_tags WHERE pattern_tags.tag_id = tags.id)"
    )


def suggest_tags(
    conn: sqlite3.Connection, prefix: str, limit: int = DEFAULT_TAG_SUGGESTION_LIMIT
) -> list[sqlite3.Row]:
    prefix = normalize_name(prefix).casefold()
    matching = [row for row in list_tags(conn) if row["name"].casefold().startswith(prefix)]
    matching.sort(key=lambda row: (-row["pattern_count"], row["name"].casefold(), row["name"]))
    return matching[:limit]
