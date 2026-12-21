import sqlite3
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse

from hoopshelf.api.deps import get_db
from hoopshelf.api.errors import ApiError

router = APIRouter(prefix="/api/files")


def find_file(conn: sqlite3.Connection, file_id: int) -> sqlite3.Row:
    row = conn.execute(
        "SELECT files.*, patterns.folder_name FROM files"
        " JOIN patterns ON patterns.id = files.pattern_id WHERE files.id = ?",
        (file_id,),
    ).fetchone()
    if row is None:
        raise ApiError(404, "file_not_found")
    return row


def resolve_inside_files_folder(request: Request, row: sqlite3.Row) -> Path:
    if not row["folder_name"]:
        raise ApiError(404, "file_not_found")
    files_dir = request.app.state.paths.pattern_files_dir(row["folder_name"]).resolve()
    path = (files_dir / row["stored_path"]).resolve()
    if not path.is_relative_to(files_dir) or not path.is_file():
        raise ApiError(404, "file_not_found")
    return path


@router.get("/{file_id}/download", operation_id="download_file", response_class=FileResponse)
def download_file(
    file_id: int, request: Request, conn: Annotated[sqlite3.Connection, Depends(get_db)]
) -> FileResponse:
    row = find_file(conn, file_id)
    path = resolve_inside_files_folder(request, row)
    return FileResponse(path, media_type="application/octet-stream", filename=_own_name(row))


@router.get("/{file_id}/view", operation_id="view_file", response_class=FileResponse)
def view_file(
    file_id: int, request: Request, conn: Annotated[sqlite3.Connection, Depends(get_db)]
) -> FileResponse:
    row = find_file(conn, file_id)
    if row["kind"] != "instruction" or not row["name"].lower().endswith(".pdf"):
        raise ApiError(404, "not_viewable")
    path = resolve_inside_files_folder(request, row)
    return FileResponse(
        path,
        media_type="application/pdf",
        filename=_own_name(row),
        content_disposition_type="inline",
    )


def _own_name(row: sqlite3.Row) -> str:
    return row["original_path"].rsplit("/", 1)[-1]
