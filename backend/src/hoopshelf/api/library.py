import sqlite3
from typing import Annotated

from fastapi import APIRouter, Depends

from hoopshelf.api.deps import get_db
from hoopshelf.api.schemas import LibrarySummary

router = APIRouter(prefix="/api/library")

SUMMARY_SQL = """
SELECT
  (SELECT COUNT(*) FROM patterns WHERE status = 'saved') AS pattern_count,
  (SELECT COUNT(*) FROM designs JOIN patterns ON patterns.id = designs.pattern_id
    WHERE patterns.status = 'saved') AS design_count,
  (SELECT COUNT(*) FROM patterns WHERE status = 'to_review') AS to_review_count
"""


@router.get("/summary", operation_id="get_library_summary", response_model=LibrarySummary)
def get_library_summary(conn: Annotated[sqlite3.Connection, Depends(get_db)]) -> LibrarySummary:
    return LibrarySummary(**dict(conn.execute(SUMMARY_SQL).fetchone()))
