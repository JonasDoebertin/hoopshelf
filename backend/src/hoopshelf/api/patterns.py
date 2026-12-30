import sqlite3
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Request, Response

from hoopshelf.api.corrections import folder_exists, rejections_as_api_errors
from hoopshelf.api.deps import get_db
from hoopshelf.api.errors import ApiError
from hoopshelf.api.presenters import present_pattern_detail, present_pattern_summaries
from hoopshelf.api.schemas import (
    MergeRequest,
    PatternDetail,
    PatternList,
    PatternSummary,
    PatternUpdate,
    SplitRequest,
    SplitResult,
)
from hoopshelf.db.connection import transaction
from hoopshelf.db.jobs import is_pattern_busy
from hoopshelf.db.patterns import (
    get_pattern,
    image_belongs_to,
    list_pattern_ids,
    update_pattern,
)
from hoopshelf.db.taxonomy import find_tag_id, get_category, set_pattern_tags
from hoopshelf.ingest.deletion import delete_from_disk, delete_rows
from hoopshelf.ingest.library import (
    FolderNameTaken,
    move_folder_for_title,
    pattern_folder_state,
    rename_pattern_folder,
)
from hoopshelf.ingest.sets import merge_patterns, split_pattern
from hoopshelf.paths import Paths
from hoopshelf.search.index import reindex_pattern
from hoopshelf.search.query import build_search_query, find_matches
from hoopshelf.settings.store import load_settings

SEARCH_TEXT_MAX_LENGTH = 200
TAG_FILTER_MAX_COUNT = 20
INDEXED_COLUMNS = {"title", "category_id", "notes"}

router = APIRouter(prefix="/api/patterns")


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
        deleted = delete_rows(conn, existing_pattern(conn, pattern_id))
    delete_from_disk(conn, request.app.state.paths, deleted)
    return Response(status_code=204)


@router.post("/{pattern_id}/split", operation_id="split_pattern", response_model=SplitResult)
def split(
    pattern_id: int,
    body: SplitRequest,
    request: Request,
    conn: Annotated[sqlite3.Connection, Depends(get_db)],
) -> SplitResult:
    with rejections_as_api_errors():
        new_ids = split_pattern(
            conn,
            request.app.state.paths,
            pattern_id,
            body.groups,
            named_after_zips=body.named_after == "zips",
        )
    request.app.state.worker.wake()
    settings = load_settings(conn)
    return SplitResult(
        patterns=present_pattern_summaries(conn, new_ids, settings),
        remaining=(
            present_pattern_detail(conn, pattern_id, settings)
            if get_pattern(conn, pattern_id) is not None
            else None
        ),
    )


@router.post(
    "/merge", operation_id="merge_patterns", status_code=201, response_model=PatternSummary
)
def merge(
    body: MergeRequest, request: Request, conn: Annotated[sqlite3.Connection, Depends(get_db)]
) -> PatternSummary:
    with rejections_as_api_errors():
        merged_id = merge_patterns(
            conn,
            request.app.state.paths,
            body.pattern_ids,
            main_pattern_id=body.main_pattern_id,
            title=body.title,
        )
    [merged] = present_pattern_summaries(conn, [merged_id], load_settings(conn))
    return merged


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
        raise folder_exists(taken) from None


def _set_tags(conn: sqlite3.Connection, pattern_id: int, tags: list[str]) -> None:
    try:
        set_pattern_tags(conn, pattern_id, tags)
    except ValueError:
        raise ApiError(
            422, "invalid_request", {"fields": [{"location": ["body", "tags"], "type": "too_long"}]}
        ) from None
