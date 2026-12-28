import sqlite3
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse

from hoopshelf.api.corrections import rejections_as_api_errors
from hoopshelf.api.deps import get_db
from hoopshelf.api.errors import ApiError
from hoopshelf.api.images import IMMUTABLE_PRIVATE
from hoopshelf.api.presenters import present_pattern_detail
from hoopshelf.api.schemas import FileUpdate, PatternDetail
from hoopshelf.ingest.corrections import delete_file, move_file
from hoopshelf.ingest.export import design_file_names, own_file_name
from hoopshelf.settings.store import load_settings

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
    name = design_file_names(conn, row["pattern_id"]).get(file_id) or own_file_name(row)
    return FileResponse(path, media_type="application/octet-stream", filename=name)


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
        filename=own_file_name(row),
        content_disposition_type="inline",
    )


@router.get("/{file_id}/page", operation_id="get_file_page", response_class=FileResponse)
def get_file_page(
    file_id: int, request: Request, conn: Annotated[sqlite3.Connection, Depends(get_db)]
) -> FileResponse:
    row = find_file(conn, file_id)
    path = request.app.state.paths.page_preview(row["pattern_id"], file_id)
    if row["page_preview_width_px"] is None or not path.is_file():
        raise ApiError(404, "image_not_found")
    return FileResponse(path, media_type="image/webp", headers={"Cache-Control": IMMUTABLE_PRIVATE})


@router.patch("/{file_id}", operation_id="update_file", response_model=PatternDetail)
def patch_file(
    file_id: int,
    body: FileUpdate,
    request: Request,
    conn: Annotated[sqlite3.Connection, Depends(get_db)],
) -> PatternDetail:
    settings = load_settings(conn)
    with rejections_as_api_errors():
        pattern_id = move_file(conn, request.app.state.paths, settings, file_id, body.design_id)
    return present_pattern_detail(conn, pattern_id, settings)


@router.delete("/{file_id}", operation_id="delete_file", response_model=PatternDetail)
def remove_file(
    file_id: int, request: Request, conn: Annotated[sqlite3.Connection, Depends(get_db)]
) -> PatternDetail:
    settings = load_settings(conn)
    with rejections_as_api_errors():
        pattern_id = delete_file(conn, request.app.state.paths, settings, file_id)
    return present_pattern_detail(conn, pattern_id, settings)
