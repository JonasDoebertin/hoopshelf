"""Routes that exist only while end-to-end tests run against the app (`HOOPSHELF_E2E=1`)."""

import shutil
import sqlite3
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response

from hoopshelf.api.deps import get_db
from hoopshelf.api.errors import ApiError
from hoopshelf.db.connection import transaction
from hoopshelf.db.jobs import list_active_jobs
from hoopshelf.paths import INTERNAL_DIR_NAME, Paths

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


def _empty_directory(directory: Path, keep: str | None = None) -> None:
    for entry in directory.iterdir():
        if entry.name == keep:
            continue
        if entry.is_dir() and not entry.is_symlink():
            shutil.rmtree(entry)
        else:
            entry.unlink()
