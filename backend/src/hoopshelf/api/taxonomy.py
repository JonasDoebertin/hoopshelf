import sqlite3
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, BeforeValidator, StringConstraints

from hoopshelf.api.deps import get_db
from hoopshelf.api.errors import ApiError
from hoopshelf.api.schemas import CategoryList, CategoryOut, TagList, TagOut
from hoopshelf.db.connection import transaction
from hoopshelf.db.taxonomy import (
    TAG_NAME_MAX_LENGTH,
    CategoryNameTaken,
    CategoryNotFound,
    delete_category,
    get_category,
    get_or_create_category,
    list_categories,
    normalize_name,
    rename_category,
    suggest_tags,
)

CATEGORY_NAME_MAX_LENGTH = 60

router = APIRouter(prefix="/api")


def _normalize_if_text(value):
    return normalize_name(value) if isinstance(value, str) else value


CategoryName = Annotated[
    str,
    BeforeValidator(_normalize_if_text),
    StringConstraints(min_length=1, max_length=CATEGORY_NAME_MAX_LENGTH),
]


class CategoryInput(BaseModel):
    name: CategoryName


def present_category(row: sqlite3.Row) -> CategoryOut:
    return CategoryOut(id=row["id"], name=row["name"], pattern_count=row["pattern_count"])


@router.get("/categories", operation_id="list_categories", response_model=CategoryList)
def get_categories(conn: Annotated[sqlite3.Connection, Depends(get_db)]) -> CategoryList:
    return CategoryList(categories=[present_category(row) for row in list_categories(conn)])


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


@router.get("/tags", operation_id="list_tags", response_model=TagList)
def get_tags(
    conn: Annotated[sqlite3.Connection, Depends(get_db)],
    q: Annotated[str, Query(max_length=TAG_NAME_MAX_LENGTH)] = "",
) -> TagList:
    return TagList(
        tags=[
            TagOut(name=row["name"], pattern_count=row["pattern_count"])
            for row in suggest_tags(conn, q)
        ]
    )
