"""Routes that exist only while end-to-end tests run against the app (`HOOPSHELF_E2E=1`)."""

import shutil
import sqlite3
from pathlib import Path
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field, field_validator

from hoopshelf.api.deps import get_db
from hoopshelf.api.errors import ApiError
from hoopshelf.db.connection import transaction
from hoopshelf.db.jobs import list_active_jobs
from hoopshelf.db.patterns import insert_pattern
from hoopshelf.paths import INTERNAL_DIR_NAME, Paths
from hoopshelf.search.index import reindex_pattern
from hoopshelf.settings.store import PREFERRED_FORMAT_CODES, save_settings

router = APIRouter(prefix="/api/testing")

LIBRARY_TABLES = (
    "patterns",
    "categories",
    "tags",
    "jobs",
    "settings",
    "pattern_search",
    "deleted_folders",
)


@router.post("/reset", status_code=204, include_in_schema=False)
def reset_library(
    request: Request, conn: Annotated[sqlite3.Connection, Depends(get_db)]
) -> Response:
    paths: Paths = request.app.state.paths
    with transaction(conn):
        if list_active_jobs(conn):
            raise ApiError(409, "jobs_active")
        for table in LIBRARY_TABLES:
            conn.execute(f"DELETE FROM {table}")
        conn.execute("DELETE FROM sqlite_sequence")
        _empty_directory(paths.previews_dir)
        _empty_directory(paths.incoming_dir)
        _empty_directory(paths.library_dir, keep=INTERNAL_DIR_NAME)
    return Response(status_code=204)


class BarePatterns(BaseModel):
    count: int = Field(ge=1, le=500)


@router.post("/bare-patterns", status_code=204, include_in_schema=False)
def add_bare_patterns(
    body: BarePatterns, conn: Annotated[sqlite3.Connection, Depends(get_db)]
) -> Response:
    """Adds saved patterns without files, titled `Pattern 001` and up, for long library lists."""
    with transaction(conn):
        for number in range(1, body.count + 1):
            title = f"Pattern {number:03d}"
            pattern_id = insert_pattern(
                conn,
                title=title,
                folder_name=f"{title} {uuid4().hex}",
                zip_name=f"{title}.zip",
                zip_size_bytes=0,
                zip_sha256=uuid4().hex,
                title_suggestion=title,
                title_suggestion_source="zip_name",
                title_suggestion_detail=f"{title}.zip",
            )
            conn.execute("UPDATE patterns SET status = 'saved' WHERE id = ?", (pattern_id,))
            reindex_pattern(conn, pattern_id)
    return Response(status_code=204)


class TestingSettings(BaseModel):
    preferred_format: str

    @field_validator("preferred_format")
    @classmethod
    def known_format(cls, code: str) -> str:
        if code not in PREFERRED_FORMAT_CODES:
            raise ValueError(f"Unsupported preferred format: {code}")
        return code


@router.post("/settings", status_code=204, include_in_schema=False)
def change_settings(
    body: TestingSettings, conn: Annotated[sqlite3.Connection, Depends(get_db)]
) -> Response:
    """Lets a test start from a library with the preferred format it needs."""
    with transaction(conn):
        save_settings(conn, body.model_dump())
    return Response(status_code=204)


def _empty_directory(directory: Path, keep: str | None = None) -> None:
    for entry in directory.iterdir():
        if entry.name == keep:
            continue
        if entry.is_dir() and not entry.is_symlink():
            shutil.rmtree(entry)
        else:
            entry.unlink()
