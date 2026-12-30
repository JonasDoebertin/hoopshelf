"""Routes that exist only while end-to-end tests run against the app (`HOOPSHELF_E2E=1`)."""

import shutil
import sqlite3
from pathlib import Path
from typing import Annotated, Self
from uuid import uuid4

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field, model_validator

import hoopshelf
from hoopshelf.api.deps import get_db
from hoopshelf.api.errors import ApiError
from hoopshelf.db.connection import transaction
from hoopshelf.db.jobs import list_active_jobs
from hoopshelf.db.patterns import insert_pattern, insert_zip
from hoopshelf.db.taxonomy import add_default_categories_once
from hoopshelf.ingest.sorting import FILE_SORTING_VERSION
from hoopshelf.paths import INTERNAL_DIR_NAME, Paths
from hoopshelf.search.index import reindex_pattern
from hoopshelf.settings.password import store_password_fingerprint
from hoopshelf.settings.store import load_settings

router = APIRouter(prefix="/api/testing")

LIBRARY_TABLES = (
    "patterns",
    "categories",
    "tags",
    "jobs",
    "settings",
    "sessions",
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
        add_default_categories_once(conn, load_settings(conn).language)
        store_password_fingerprint(conn, request.app.state.config)
        _empty_directory(paths.previews_dir)
        _empty_directory(paths.incoming_dir)
        _empty_directory(paths.library_dir, keep=INTERNAL_DIR_NAME)
    request.app.state.password_state.forget()
    request.app.state.update_checker.forget()
    request.app.state.latest_release = None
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
                title_suggestion=title,
                title_suggestion_source="zip_name",
                title_suggestion_detail=f"{title}.zip",
                file_sorting_version=FILE_SORTING_VERSION,
            )
            insert_zip(
                conn, pattern_id=pattern_id, name=f"{title}.zip", size_bytes=0, sha256=uuid4().hex
            )
            conn.execute("UPDATE patterns SET status = 'saved' WHERE id = ?", (pattern_id,))
            reindex_pattern(conn, pattern_id)
    return Response(status_code=204)


class LatestRelease(BaseModel):
    """The release the fake update service announces: a tag, or an error status instead."""

    tag_name: str | None = None
    status: int | None = Field(default=None, ge=400, le=599)

    @model_validator(mode="after")
    def _tag_or_status(self) -> Self:
        if (self.tag_name is None) == (self.status is None):
            raise ValueError("Give either tag_name or status")
        return self


@router.put("/latest-release", status_code=204, include_in_schema=False)
def set_latest_release(body: LatestRelease, request: Request) -> Response:
    request.app.state.latest_release = body
    request.app.state.update_checker.forget()
    return Response(status_code=204)


@router.get("/latest-release", response_model=None, include_in_schema=False)
def get_latest_release(request: Request) -> Response | dict:
    """Stands in for GitHub's latest release; without a chosen release it is the running one."""
    release: LatestRelease | None = request.app.state.latest_release
    if release is None:
        return {"tag_name": f"v{hoopshelf.__version__}"}
    if release.status is not None:
        return Response(status_code=release.status)
    return {"tag_name": release.tag_name}


def _empty_directory(directory: Path, keep: str | None = None) -> None:
    for entry in directory.iterdir():
        if entry.name == keep:
            continue
        if entry.is_dir() and not entry.is_symlink():
            shutil.rmtree(entry)
        else:
            entry.unlink()
