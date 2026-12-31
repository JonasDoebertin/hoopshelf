import sqlite3
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel

from hoopshelf.api.deps import get_db
from hoopshelf.api.errors import ApiError
from hoopshelf.api.schemas import (
    CategoryList,
    CategoryName,
    CategoryOut,
    RequiredTagName,
    TagList,
    TagOut,
)
from hoopshelf.db.connection import read_snapshot, transaction
from hoopshelf.db.taxonomy import (
    TAG_NAME_MAX_LENGTH,
    CategoryNameTaken,
    CategoryNotFound,
    TagNameTaken,
    TagNotFound,
    add_missing_default_categories,
    delete_category,
    delete_tag,
    get_category,
    get_or_create_category,
    get_tag,
    list_categories,
    list_missing_default_names,
    list_tags,
    merge_tags,
    rename_category,
    rename_tag,
    suggest_tags,
)
from hoopshelf.settings.store import load_settings

router = APIRouter(prefix="/api")


class CategoryInput(BaseModel):
    name: CategoryName


class TagInput(BaseModel):
    name: RequiredTagName


class TagMerge(BaseModel):
    into_tag_id: int


def present_category(row: sqlite3.Row) -> CategoryOut:
    return CategoryOut(id=row["id"], name=row["name"], pattern_count=row["pattern_count"])


def present_categories(conn: sqlite3.Connection) -> CategoryList:
    with read_snapshot(conn):
        return CategoryList(
            categories=[present_category(row) for row in list_categories(conn)],
            missing_defaults=list_missing_default_names(conn, load_settings(conn).language),
        )


@router.get("/categories", operation_id="list_categories", response_model=CategoryList)
def get_categories(conn: Annotated[sqlite3.Connection, Depends(get_db)]) -> CategoryList:
    return present_categories(conn)


@router.post(
    "/categories/defaults", operation_id="add_missing_defaults", response_model=CategoryList
)
def add_missing_defaults(
    conn: Annotated[sqlite3.Connection, Depends(get_db)],
) -> CategoryList:
    with transaction(conn):
        add_missing_default_categories(conn, load_settings(conn).language)
    return present_categories(conn)


@router.post(
    "/categories",
    operation_id="create_category",
    response_model=CategoryOut,
    status_code=201,
    responses={200: {"model": CategoryOut}},
)
def create_category(
    body: CategoryInput, response: Response, conn: Annotated[sqlite3.Connection, Depends(get_db)]
) -> CategoryOut:
    with transaction(conn):
        category_id, created = get_or_create_category(conn, body.name)
    if not created:
        response.status_code = 200
    return present_category(get_category(conn, category_id))


@router.patch(
    "/categories/{category_id}", operation_id="rename_category", response_model=CategoryOut
)
def patch_category(
    category_id: int, body: CategoryInput, conn: Annotated[sqlite3.Connection, Depends(get_db)]
) -> CategoryOut:
    try:
        with transaction(conn):
            rename_category(conn, category_id, body.name)
    except CategoryNotFound:
        raise ApiError(404, "category_not_found") from None
    except CategoryNameTaken:
        raise ApiError(409, "category_exists") from None
    return present_category(get_category(conn, category_id))


@router.delete("/categories/{category_id}", operation_id="delete_category", status_code=204)
def remove_category(
    category_id: int, conn: Annotated[sqlite3.Connection, Depends(get_db)]
) -> Response:
    try:
        with transaction(conn):
            delete_category(conn, category_id)
    except CategoryNotFound:
        raise ApiError(404, "category_not_found") from None
    return Response(status_code=204)


def present_tag(row: sqlite3.Row) -> TagOut:
    return TagOut(id=row["id"], name=row["name"], pattern_count=row["pattern_count"])


@router.get("/tags", operation_id="suggest_tags", response_model=TagList)
def get_tag_suggestions(
    conn: Annotated[sqlite3.Connection, Depends(get_db)],
    q: Annotated[str, Query(max_length=TAG_NAME_MAX_LENGTH)] = "",
) -> TagList:
    """The most used tags that start with the query."""
    return TagList(tags=[present_tag(row) for row in suggest_tags(conn, q)])


@router.get("/tags/all", operation_id="list_tags", response_model=TagList)
def get_tags(conn: Annotated[sqlite3.Connection, Depends(get_db)]) -> TagList:
    """Every tag by name."""
    return TagList(tags=[present_tag(row) for row in list_tags(conn)])


@router.patch("/tags/{tag_id}", operation_id="rename_tag", response_model=TagOut)
def patch_tag(
    tag_id: int, body: TagInput, conn: Annotated[sqlite3.Connection, Depends(get_db)]
) -> TagOut:
    try:
        with transaction(conn):
            rename_tag(conn, tag_id, body.name)
            return present_tag(get_tag(conn, tag_id))
    except TagNotFound:
        raise ApiError(404, "tag_not_found") from None
    except TagNameTaken:
        raise ApiError(409, "tag_exists") from None


@router.post("/tags/{tag_id}/merge", operation_id="merge_tag", response_model=TagOut)
def merge_tag(
    tag_id: int, body: TagMerge, conn: Annotated[sqlite3.Connection, Depends(get_db)]
) -> TagOut:
    """Moves the patterns of a tag to another one and answers that one."""
    try:
        with transaction(conn):
            merge_tags(conn, tag_id, body.into_tag_id)
            return present_tag(get_tag(conn, body.into_tag_id))
    except TagNotFound:
        raise ApiError(404, "tag_not_found") from None


@router.delete("/tags/{tag_id}", operation_id="delete_tag", status_code=204)
def remove_tag(tag_id: int, conn: Annotated[sqlite3.Connection, Depends(get_db)]) -> Response:
    try:
        with transaction(conn):
            delete_tag(conn, tag_id)
    except TagNotFound:
        raise ApiError(404, "tag_not_found") from None
    return Response(status_code=204)
