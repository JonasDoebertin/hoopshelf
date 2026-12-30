import sqlite3
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import FileResponse

from hoopshelf.api.archives import archive_response, contained_file, stored_entries
from hoopshelf.api.deps import get_db
from hoopshelf.api.errors import ApiError
from hoopshelf.db.patterns import get_pattern, list_zips
from hoopshelf.ingest.export import download_file_name, format_archive_files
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
    original = contained_file(original_dir, name)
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
    files = format_archive_files(conn, pattern_id, code)
    if not files:
        raise ApiError(404, "format_not_in_pattern")
    return archive_response(
        paths, stored_entries(files_dir, files), download_file_name(pattern["title"], code)
    )


def _finalized_pattern(request: Request, conn: sqlite3.Connection, pattern_id: int) -> sqlite3.Row:
    pattern = get_pattern(conn, pattern_id)
    if pattern is None:
        raise ApiError(404, "pattern_not_found")
    if not has_pattern_folder(request.app.state.paths, pattern["folder_name"]):
        raise ApiError(404, "file_not_found")
    return pattern
