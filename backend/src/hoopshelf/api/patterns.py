import logging
import shutil
import sqlite3
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Request, Response

from hoopshelf.api.deps import get_db
from hoopshelf.api.errors import ApiError
from hoopshelf.api.presenters import present_pattern_detail, present_pattern_summaries
from hoopshelf.api.schemas import PatternDetail, PatternList, PatternUpdate
from hoopshelf.db.connection import transaction
from hoopshelf.db.jobs import fail_job, is_pattern_busy, list_active_jobs_of_pattern
from hoopshelf.db.patterns import (
    add_folder_tombstone,
    delete_pattern_rows,
    get_pattern,
    image_belongs_to,
    list_pattern_ids,
    remove_folder_tombstone,
    update_pattern,
)
from hoopshelf.db.taxonomy import find_tag_id, get_category, set_pattern_tags
from hoopshelf.ingest.library import (
    FolderNameTaken,
    delete_pattern_folder,
    is_plain_component,
    move_folder_for_title,
    pattern_folder_state,
    rename_pattern_folder,
)
from hoopshelf.paths import Paths
from hoopshelf.search.index import reindex_pattern
from hoopshelf.search.query import build_search_query, find_matches
from hoopshelf.settings.store import load_settings

SEARCH_TEXT_MAX_LENGTH = 200
TAG_FILTER_MAX_COUNT = 20
INDEXED_COLUMNS = {"title", "category_id", "notes"}

router = APIRouter(prefix="/api/patterns")
logger = logging.getLogger(__name__)


@router.get("", operation_id="list_patterns", response_model=PatternList)
def list_patterns(
    conn: Annotated[sqlite3.Connection, Depends(get_db)],
    q: Annotated[str | None, Query(max_length=SEARCH_TEXT_MAX_LENGTH)] = None,
    status: Literal["to_review", "saved"] | None = None,
    category_id: int | None = None,
    tag: Annotated[list[str] | None, Query(max_length=TAG_FILTER_MAX_COUNT)] = None,
    sort: Literal["newest", "oldest", "title_asc", "title_desc"] = "newest",
    limit: Annotated[int, Query(ge=1, le=200)] = 60,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PatternList:
    found_tag_ids = [find_tag_id(conn, name) for name in tag or []]
    tag_ids = [tag_id for tag_id in found_tag_ids if tag_id is not None]
    if len(tag_ids) < len(found_tag_ids):
        return PatternList(items=[], total=0)
    search = build_search_query(q) if q else None
    pattern_ids, total = list_pattern_ids(
        conn,
        sort=sort,
        limit=limit,
        offset=offset,
        status=status,
        category_id=category_id,
        tag_ids=tag_ids,
        search=search,
    )
    matches = find_matches(conn, search, pattern_ids) if search else None
    items = present_pattern_summaries(conn, pattern_ids, load_settings(conn), matches)
    return PatternList(items=items, total=total)


@router.get("/{pattern_id}", operation_id="get_pattern", response_model=PatternDetail)
def get_pattern_detail(
    pattern_id: int, conn: Annotated[sqlite3.Connection, Depends(get_db)]
) -> PatternDetail:
    return present_pattern_detail(conn, pattern_id, load_settings(conn))


@router.patch("/{pattern_id}", operation_id="update_pattern", response_model=PatternDetail)
def patch_pattern(
    pattern_id: int,
    body: PatternUpdate,
    request: Request,
    conn: Annotated[sqlite3.Connection, Depends(get_db)],
) -> PatternDetail:
    paths: Paths = request.app.state.paths
    changes = body.model_dump(exclude_unset=True)
    tags = changes.pop("tags", None)
    renamed: tuple[str, str] | None = None
    try:
        with transaction(conn):
            pattern = existing_pattern(conn, pattern_id)
            if changes.get("title") == pattern["title"]:
                del changes["title"]
            _check_update(conn, paths, pattern, changes)
            if "title" in changes:
                changes["folder_name"] = _move_folder(paths, pattern, changes["title"])
                if changes["folder_name"] != pattern["folder_name"]:
                    renamed = pattern["folder_name"], changes["folder_name"]
            if changes or tags is not None:
                update_pattern(conn, pattern_id, changes)
            if tags is not None:
                _set_tags(conn, pattern_id, tags)
            elif changes.keys() & INDEXED_COLUMNS:
                reindex_pattern(conn, pattern_id)
    except BaseException:
        if renamed is not None:
            old_name, new_name = renamed
            rename_pattern_folder(paths, new_name, old_name)
        raise
    return present_pattern_detail(conn, pattern_id, load_settings(conn))


@router.delete("/{pattern_id}", operation_id="delete_pattern", status_code=204)
def delete_pattern(
    pattern_id: int, request: Request, conn: Annotated[sqlite3.Connection, Depends(get_db)]
) -> Response:
    with transaction(conn):
        pattern = existing_pattern(conn, pattern_id)
        folder_name = pattern["folder_name"]
        active_jobs = list_active_jobs_of_pattern(conn, pattern_id)
        for job in active_jobs:
            fail_job(conn, job.id, "discarded")
        delete_pattern_rows(conn, pattern_id)
        if is_plain_component(folder_name):
            add_folder_tombstone(conn, folder_name)
    removed = _remove_from_disk(request.app.state.paths, folder_name, pattern_id)
    if removed and not active_jobs and is_plain_component(folder_name):
        _forget_tombstone(conn, folder_name)
    return Response(status_code=204)


def _forget_tombstone(conn: sqlite3.Connection, folder_name: str) -> None:
    """The pattern is gone either way; a tombstone left behind is cleared at the next start."""
    try:
        with transaction(conn):
            remove_folder_tombstone(conn, folder_name)
    except sqlite3.Error:
        logger.warning(
            "The tombstone of folder %r stays until the next start", folder_name, exc_info=True
        )


def existing_pattern(conn: sqlite3.Connection, pattern_id: int) -> sqlite3.Row:
    pattern = get_pattern(conn, pattern_id)
    if pattern is None:
        raise ApiError(404, "pattern_not_found")
    return pattern


def _check_update(
    conn: sqlite3.Connection, paths: Paths, pattern: sqlite3.Row, changes: dict
) -> None:
    pattern_id = pattern["id"]
    if "status" in changes and is_pattern_busy(conn, pattern_id):
        raise ApiError(409, "pattern_busy")
    if "title" in changes:
        _check_folder_can_move(conn, paths, pattern)
    category_id = changes.get("category_id")
    if category_id is not None and get_category(conn, category_id) is None:
        raise ApiError(
            422,
            "invalid_request",
            {"fields": [{"location": ["body", "category_id"], "type": "not_found"}]},
        )
    cover_image_id = changes.get("cover_image_id")
    if cover_image_id is not None and not image_belongs_to(conn, cover_image_id, pattern_id):
        raise ApiError(422, "invalid_cover")


def _check_folder_can_move(conn: sqlite3.Connection, paths: Paths, pattern: sqlite3.Row) -> None:
    state = pattern_folder_state(conn, paths, pattern["id"], pattern["folder_name"])
    if state == "busy":
        raise ApiError(409, "pattern_busy")
    if state == "missing":
        raise ApiError(409, "pattern_folder_missing")


def _move_folder(paths: Paths, pattern: sqlite3.Row, title: str) -> str:
    try:
        return move_folder_for_title(paths, pattern["id"], pattern["folder_name"], title)
    except FolderNameTaken as taken:
        raise ApiError(409, "folder_exists", {"folder_name": taken.folder_name}) from None


def _set_tags(conn: sqlite3.Connection, pattern_id: int, tags: list[str]) -> None:
    try:
        set_pattern_tags(conn, pattern_id, tags)
    except ValueError:
        raise ApiError(
            422, "invalid_request", {"fields": [{"location": ["body", "tags"], "type": "too_long"}]}
        ) from None


def _remove_from_disk(paths: Paths, folder_name: str, pattern_id: int) -> bool:
    """Remove the folder and previews of a deleted pattern; returns whether that worked."""
    try:
        if is_plain_component(folder_name):
            delete_pattern_folder(paths, folder_name, pattern_id)
        else:
            shutil.rmtree(paths.pattern_previews_dir(pattern_id), ignore_errors=True)
    except OSError:
        logger.warning(
            "Files of deleted pattern %d stay on disk until the next start",
            pattern_id,
            exc_info=True,
        )
        return False
    return True
