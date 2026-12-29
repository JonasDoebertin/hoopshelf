import sqlite3
import uuid
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from hoopshelf.api.deps import get_db
from hoopshelf.api.errors import ApiError
from hoopshelf.db.patterns import get_pattern, list_files, list_zips
from hoopshelf.ingest.export import design_file_names, download_file_name, write_format_archive
from hoopshelf.ingest.library import has_pattern_folder, is_plain_component

router = APIRouter(prefix="/api/patterns")


@router.get(
    "/{pattern_id}/originals/{zip_id}",
    operation_id="download_original",
    response_class=FileResponse,
)
def download_original(
    pattern_id: int,
    zip_id: int,
    request: Request,
    conn: Annotated[sqlite3.Connection, Depends(get_db)],
) -> FileResponse:
    pattern = _finalized_pattern(request, conn, pattern_id)
    name = next((row["name"] for row in list_zips(conn, pattern_id) if row["id"] == zip_id), "")
    if not is_plain_component(name):
        raise ApiError(404, "file_not_found")
    original_dir = request.app.state.paths.pattern_original_dir(pattern["folder_name"]).resolve()
    original = _contained_file(original_dir, name)
    return FileResponse(original, media_type="application/zip", filename=name)


@router.get("/{pattern_id}/download", operation_id="download_format", response_class=FileResponse)
def download_format(
    pattern_id: int,
    request: Request,
    conn: Annotated[sqlite3.Connection, Depends(get_db)],
    format: Annotated[str, Query(min_length=1, max_length=20)],
) -> FileResponse:
    pattern = _finalized_pattern(request, conn, pattern_id)
    paths = request.app.state.paths
    code = format.upper()
    files_dir = paths.pattern_files_dir(pattern["folder_name"]).resolve()
    entries = _format_entries(conn, pattern_id, code, files_dir)
    if not entries:
        raise ApiError(404, "format_not_in_pattern")

    paths.outgoing_dir.mkdir(parents=True, exist_ok=True)
    archive = paths.outgoing_dir / f"{uuid.uuid4().hex}.zip"
    try:
        write_format_archive(entries, archive)
    except FileNotFoundError as error:
        archive.unlink(missing_ok=True)
        raise ApiError(404, "file_not_found") from error
    except BaseException:
        archive.unlink(missing_ok=True)
        raise
    return FileResponse(
        archive,
        media_type="application/zip",
        filename=download_file_name(pattern["title"], code),
        background=BackgroundTask(archive.unlink, missing_ok=True),
    )


def _finalized_pattern(request: Request, conn: sqlite3.Connection, pattern_id: int) -> sqlite3.Row:
    pattern = get_pattern(conn, pattern_id)
    if pattern is None:
        raise ApiError(404, "pattern_not_found")
    if not has_pattern_folder(request.app.state.paths, pattern["folder_name"]):
        raise ApiError(404, "file_not_found")
    return pattern


def _format_entries(
    conn: sqlite3.Connection, pattern_id: int, code: str, files_dir: Path
) -> list[tuple[str, Path]]:
    files = {file["id"]: file for file in list_files(conn, pattern_id)}
    return [
        (name, _contained_file(files_dir, files[file_id]["stored_path"]))
        for file_id, name in design_file_names(conn, pattern_id).items()
        if files[file_id]["kind"] == "embroidery" and files[file_id]["format"] == code
    ]


def _contained_file(resolved_dir: Path, relative_path: str) -> Path:
    path = (resolved_dir / relative_path).resolve()
    if not path.is_relative_to(resolved_dir) or not path.is_file():
        raise ApiError(404, "file_not_found")
    return path
