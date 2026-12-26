import json
import sqlite3
import unicodedata

from pydantic import TypeAdapter, ValidationError

from hoopshelf.ai.client import Suggestion
from hoopshelf.api.schemas import CategoryName, PatternTitle, TagName
from hoopshelf.db.patterns import get_pattern, touch_pattern, update_pattern
from hoopshelf.db.taxonomy import (
    current_category_name,
    delete_category_if_unused,
    get_category,
    get_or_create_category,
    list_pattern_tag_names,
    normalize_name,
    set_pattern_tags,
)
from hoopshelf.ingest.library import (
    move_folder_for_title,
    pattern_folder_state,
    rename_pattern_folder,
)
from hoopshelf.paths import Paths
from hoopshelf.search.index import reindex_pattern

PENDING = "pending"
ACCEPTED = "accepted"
DISMISSED = "dismissed"

_TITLE = TypeAdapter(PatternTitle)
_CATEGORY = TypeAdapter(CategoryName)
_TAG = TypeAdapter(TagName)


class SuggestionNotFound(Exception):
    pass


class PatternBusy(Exception):
    pass


class PatternFolderMissing(Exception):
    pass


class InvalidSuggestion(Exception):
    """A stored value that a user could not have entered in the same field."""

    def __init__(self, field: str, error_type: str):
        super().__init__(field)
        self.field = field
        self.error_type = error_type


def store_suggestion(conn: sqlite3.Connection, pattern_id: int, suggestion: Suggestion) -> None:
    """Replace the stored suggestions; values the pattern already has are left out.

    A pattern deleted while the AI service answered is left alone.
    """
    pattern = get_pattern(conn, pattern_id)
    if pattern is None:
        return
    category = (
        get_category(conn, pattern["category_id"]) if pattern["category_id"] is not None else None
    )
    title = _valid_or_none(_TITLE, suggestion.title)
    category_name = _valid_or_none(_CATEGORY, suggestion.category)
    if category_name:
        category_name = current_category_name(conn, category_name)
    known_tags = {_folded(name) for name in list_pattern_tag_names(conn, pattern_id)}
    tags: dict[str, str] = {}
    for tag in suggestion.tags:
        name = _valid_or_none(_TAG, tag)
        if name and _folded(name) not in known_tags:
            tags.setdefault(_folded(name), name)
    _write(
        conn,
        pattern_id,
        {
            "status": "ready",
            "error_code": None,
            "title": (
                {"value": title, "state": PENDING, "previous": None}
                if title and _folded(title) != _folded(pattern["title"])
                else None
            ),
            "category": (
                {
                    "value": category_name,
                    "state": PENDING,
                    "previous": None,
                    "applied_id": None,
                    "created_id": None,
                }
                if category_name
                and not (category and _folded(category_name) == _folded(category["name"]))
                else None
            ),
            "tags": [{"value": name, "state": PENDING, "added": False} for name in tags.values()],
        },
    )


def store_failure(conn: sqlite3.Connection, pattern_id: int, error_code: str) -> None:
    """Record why the AI service made no suggestions; a deleted pattern is left alone.

    Suggestions from an earlier answer stay, so a failed "Ask AI again" takes none of them away.
    """
    pattern = get_pattern(conn, pattern_id)
    if pattern is None:
        return
    earlier = json.loads(pattern["ai_state"]) if pattern["ai_state"] is not None else None
    if earlier is not None and earlier["status"] == "ready":
        _write(conn, pattern_id, {**earlier, "error_code": error_code})
        return
    _write(
        conn,
        pattern_id,
        {"status": "failed", "error_code": error_code, "title": None, "category": None, "tags": []},
    )


def set_title_state(conn: sqlite3.Connection, paths: Paths, pattern_id: int, state: str) -> None:
    pattern, ai = _load(conn, pattern_id)
    item = _required(ai["title"])
    title = pattern["title"]
    if item["state"] != state:
        if state == ACCEPTED:
            title = _validated(_TITLE, "title", item["value"])
            item["previous"] = pattern["title"]
        elif item["state"] == ACCEPTED:
            if _composed(pattern["title"]) == _composed(item["value"]):
                title = item.get("previous") or pattern["title"]
            item["previous"] = None
        item["state"] = state
    _write(conn, pattern_id, ai)
    _retitle(conn, paths, pattern, title)


def set_category_state(conn: sqlite3.Connection, pattern_id: int, state: str) -> None:
    pattern, ai = _load(conn, pattern_id)
    item = _required(ai["category"])
    if item["state"] != state:
        if state == ACCEPTED:
            name = _validated(_CATEGORY, "category", item["value"])
            category_id, created = get_or_create_category(conn, name)
            item["previous"] = pattern["category_id"]
            item["applied_id"] = category_id
            item["created_id"] = category_id if created else None
            _set_category(conn, pattern_id, category_id)
        elif item["state"] == ACCEPTED:
            applied_id = item.get("applied_id")
            if applied_id is not None and pattern["category_id"] == applied_id:
                _restore_category(conn, pattern_id, item.get("previous"), item.get("created_id"))
            item["previous"] = item["applied_id"] = item["created_id"] = None
        item["state"] = state
    _write(conn, pattern_id, ai)


def set_tag_state(conn: sqlite3.Connection, pattern_id: int, tag: str, state: str) -> None:
    _, ai = _load(conn, pattern_id)
    wanted = _folded(normalize_name(tag))
    item = _required(next((item for item in ai["tags"] if _folded(item["value"]) == wanted), None))
    if item["state"] != state:
        if state == ACCEPTED:
            item["added"] = _add_tag(conn, pattern_id, _validated(_TAG, "tags", item["value"]))
        elif item["state"] == ACCEPTED:
            if item.get("added"):
                _remove_tag(conn, pattern_id, item["value"])
            item["added"] = False
        item["state"] = state
    _write(conn, pattern_id, ai)


def dismiss_pending_tags(conn: sqlite3.Connection, pattern_id: int) -> None:
    _, ai = _load(conn, pattern_id)
    if not ai["tags"]:
        raise SuggestionNotFound(pattern_id)
    for item in ai["tags"]:
        if item["state"] == PENDING:
            item["state"] = DISMISSED
    _write(conn, pattern_id, ai)


def _load(conn: sqlite3.Connection, pattern_id: int) -> tuple[sqlite3.Row, dict]:
    pattern = get_pattern(conn, pattern_id)
    if pattern is None or pattern["ai_state"] is None:
        raise SuggestionNotFound(pattern_id)
    return pattern, json.loads(pattern["ai_state"])


def _required(item: dict | None) -> dict:
    if item is None:
        raise SuggestionNotFound()
    return item


def _write(conn: sqlite3.Connection, pattern_id: int, ai: dict) -> None:
    conn.execute("UPDATE patterns SET ai_state = ? WHERE id = ?", (json.dumps(ai), pattern_id))


def _composed(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def _folded(text: str) -> str:
    return _composed(text).casefold()


def _valid_or_none(adapter: TypeAdapter, value: str | None) -> str | None:
    if value is None:
        return None
    try:
        return adapter.validate_python(_visible_text(value)) or None
    except ValidationError:
        return None


def _visible_text(text: str) -> str:
    """Control characters become spaces and format characters such as U+200B disappear."""
    characters = (
        " " if unicodedata.category(character) == "Cc" else character
        for character in text
        if unicodedata.category(character) != "Cf"
    )
    return " ".join("".join(characters).split())


def _validated(adapter: TypeAdapter, field: str, value: object) -> str:
    try:
        valid = adapter.validate_python(value)
    except ValidationError as error:
        raise InvalidSuggestion(field, error.errors()[0]["type"]) from None
    if not valid:
        raise InvalidSuggestion(field, "string_too_short")
    return valid


def _retitle(conn: sqlite3.Connection, paths: Paths, pattern: sqlite3.Row, title: str) -> None:
    """Change the title as an edit of the title field does, renaming the folder with it."""
    pattern_id, old_folder_name = pattern["id"], pattern["folder_name"]
    if title == pattern["title"]:
        return
    state = pattern_folder_state(conn, paths, pattern_id, old_folder_name)
    if state == "busy":
        raise PatternBusy(pattern_id)
    if state == "missing":
        raise PatternFolderMissing(pattern_id)
    folder_name = move_folder_for_title(paths, pattern_id, old_folder_name, title)
    try:
        update_pattern(conn, pattern_id, {"title": title, "folder_name": folder_name})
        reindex_pattern(conn, pattern_id)
    except BaseException:
        if folder_name != old_folder_name:
            rename_pattern_folder(paths, folder_name, old_folder_name)
        raise


def _restore_category(
    conn: sqlite3.Connection, pattern_id: int, previous_id: int | None, created_id: int | None
) -> None:
    if previous_id is not None and get_category(conn, previous_id) is None:
        previous_id = None
    _set_category(conn, pattern_id, previous_id)
    if created_id is not None:
        delete_category_if_unused(conn, created_id)


def _set_category(conn: sqlite3.Connection, pattern_id: int, category_id: int | None) -> None:
    update_pattern(conn, pattern_id, {"category_id": category_id})
    reindex_pattern(conn, pattern_id)


def _add_tag(conn: sqlite3.Connection, pattern_id: int, name: str) -> bool:
    """Add the tag unless the pattern has it; returns whether it was added."""
    current = list_pattern_tag_names(conn, pattern_id)
    if any(_folded(existing) == _folded(name) for existing in current):
        return False
    set_pattern_tags(conn, pattern_id, [*current, name])
    touch_pattern(conn, pattern_id)
    return True


def _remove_tag(conn: sqlite3.Connection, pattern_id: int, name: str) -> None:
    current = list_pattern_tag_names(conn, pattern_id)
    set_pattern_tags(conn, pattern_id, [tag for tag in current if _folded(tag) != _folded(name)])
    touch_pattern(conn, pattern_id)
