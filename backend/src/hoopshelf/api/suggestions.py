import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, Request

from hoopshelf.ai.suggestions import (
    FolderTaken,
    InvalidSuggestion,
    PatternBusy,
    SuggestionNotFound,
    dismiss_pending_tags,
    set_category_state,
    set_tag_state,
    set_title_state,
)
from hoopshelf.api.deps import get_db
from hoopshelf.api.errors import ApiError
from hoopshelf.api.presenters import present_pattern_detail
from hoopshelf.api.schemas import PatternDetail, SuggestionUpdate, TagSuggestionsDismissal
from hoopshelf.db.connection import transaction
from hoopshelf.db.patterns import get_pattern
from hoopshelf.ingest.library import rename_pattern_folder
from hoopshelf.paths import Paths
from hoopshelf.settings.store import load_settings

router = APIRouter(prefix="/api/patterns/{pattern_id}/suggestions")


@router.put("/title", operation_id="set_title_suggestion_state", response_model=PatternDetail)
def put_title_suggestion(
    pattern_id: int,
    body: SuggestionUpdate,
    request: Request,
    conn: Annotated[sqlite3.Connection, Depends(get_db)],
) -> PatternDetail:
    paths: Paths = request.app.state.paths
    renamed: tuple[str, str] | None = None
    try:
        with _suggestion_errors(), transaction(conn):
            old_folder_name = _existing_pattern(conn, pattern_id)["folder_name"]
            set_title_state(conn, paths, pattern_id, body.state)
            new_folder_name = get_pattern(conn, pattern_id)["folder_name"]
            if new_folder_name != old_folder_name:
                renamed = old_folder_name, new_folder_name
    except BaseException:
        if renamed is not None:
            old_folder_name, new_folder_name = renamed
            rename_pattern_folder(paths, new_folder_name, old_folder_name)
        raise
    return present_pattern_detail(conn, pattern_id, load_settings(conn))


@router.put("/category", operation_id="set_category_suggestion_state", response_model=PatternDetail)
def put_category_suggestion(
    pattern_id: int,
    body: SuggestionUpdate,
    conn: Annotated[sqlite3.Connection, Depends(get_db)],
) -> PatternDetail:
    with _suggestion_errors(), transaction(conn):
        _existing_pattern(conn, pattern_id)
        set_category_state(conn, pattern_id, body.state)
    return present_pattern_detail(conn, pattern_id, load_settings(conn))


@router.put("/tags", operation_id="dismiss_tag_suggestions", response_model=PatternDetail)
def put_tag_suggestions(
    pattern_id: int,
    body: TagSuggestionsDismissal,
    conn: Annotated[sqlite3.Connection, Depends(get_db)],
) -> PatternDetail:
    with _suggestion_errors(), transaction(conn):
        _existing_pattern(conn, pattern_id)
        dismiss_pending_tags(conn, pattern_id)
    return present_pattern_detail(conn, pattern_id, load_settings(conn))


@router.put(
    "/tags/{tag:path}", operation_id="set_tag_suggestion_state", response_model=PatternDetail
)
def put_tag_suggestion(
    pattern_id: int,
    tag: str,
    body: SuggestionUpdate,
    conn: Annotated[sqlite3.Connection, Depends(get_db)],
) -> PatternDetail:
    with _suggestion_errors(), transaction(conn):
        _existing_pattern(conn, pattern_id)
        set_tag_state(conn, pattern_id, tag, body.state)
    return present_pattern_detail(conn, pattern_id, load_settings(conn))


def _existing_pattern(conn: sqlite3.Connection, pattern_id: int) -> sqlite3.Row:
    pattern = get_pattern(conn, pattern_id)
    if pattern is None:
        raise ApiError(404, "pattern_not_found")
    return pattern


@contextmanager
def _suggestion_errors() -> Iterator[None]:
    try:
        yield
    except SuggestionNotFound:
        raise ApiError(404, "suggestion_not_found") from None
    except PatternBusy:
        raise ApiError(409, "pattern_busy") from None
    except FolderTaken as taken:
        raise ApiError(409, "folder_exists", {"folder_name": taken.folder_name}) from None
    except InvalidSuggestion as invalid:
        raise ApiError(
            422,
            "invalid_request",
            {"fields": [{"location": ["suggestion", invalid.field], "type": invalid.error_type}]},
        ) from None
