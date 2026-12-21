import sqlite3
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query

from hoopshelf.api.deps import get_db
from hoopshelf.api.errors import ApiError
from hoopshelf.api.presenters import present_pattern_detail, present_pattern_summaries
from hoopshelf.api.schemas import PatternDetail, PatternList
from hoopshelf.settings.store import load_settings

router = APIRouter(prefix="/api/patterns")


@router.get("", operation_id="list_patterns", response_model=PatternList)
def list_patterns(
    conn: Annotated[sqlite3.Connection, Depends(get_db)],
    status: Literal["to_review", "saved"] | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 60,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PatternList:
    total = conn.execute(
        "SELECT COUNT(*) FROM patterns WHERE ?1 IS NULL OR status = ?1", (status,)
    ).fetchone()[0]
    pattern_ids = [
        row["id"]
        for row in conn.execute(
            "SELECT id FROM patterns WHERE ?1 IS NULL OR status = ?1"
            " ORDER BY created_at DESC, id DESC LIMIT ?2 OFFSET ?3",
            (status, limit, offset),
        )
    ]
    items = present_pattern_summaries(conn, pattern_ids, load_settings(conn))
    return PatternList(items=items, total=total)


@router.get("/{pattern_id}", operation_id="get_pattern", response_model=PatternDetail)
def get_pattern_detail(
    pattern_id: int, conn: Annotated[sqlite3.Connection, Depends(get_db)]
) -> PatternDetail:
    detail = present_pattern_detail(conn, pattern_id, load_settings(conn))
    if detail is None:
        raise ApiError(404, "pattern_not_found")
    return detail
