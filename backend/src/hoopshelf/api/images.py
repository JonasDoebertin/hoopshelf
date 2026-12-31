import sqlite3
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse

from hoopshelf.api.corrections import rejections_as_api_errors
from hoopshelf.api.deps import get_db
from hoopshelf.api.errors import ApiError
from hoopshelf.api.presenters import present_pattern_detail
from hoopshelf.api.schemas import ImageUpdate, PatternDetail
from hoopshelf.ingest.pattern_files import set_photo_hidden
from hoopshelf.settings.store import load_settings

router = APIRouter(prefix="/api/images")

IMMUTABLE_PRIVATE = "private, max-age=31536000, immutable"


def serve_derivative(
    request: Request, conn: sqlite3.Connection, image_id: int, size: Literal["thumb", "full"]
) -> FileResponse:
    row = conn.execute("SELECT pattern_id FROM images WHERE id = ?", (image_id,)).fetchone()
    path: Path | None = (
        request.app.state.paths.image_derivative(row["pattern_id"], image_id, size) if row else None
    )
    if path is None or not path.is_file():
        raise ApiError(404, "image_not_found")
    return FileResponse(path, media_type="image/webp", headers={"Cache-Control": IMMUTABLE_PRIVATE})


@router.get("/{image_id}/thumb", operation_id="get_image_thumb", response_class=FileResponse)
def get_image_thumb(
    image_id: int, request: Request, conn: Annotated[sqlite3.Connection, Depends(get_db)]
) -> FileResponse:
    return serve_derivative(request, conn, image_id, "thumb")


@router.get("/{image_id}/full", operation_id="get_image_full", response_class=FileResponse)
def get_image_full(
    image_id: int, request: Request, conn: Annotated[sqlite3.Connection, Depends(get_db)]
) -> FileResponse:
    return serve_derivative(request, conn, image_id, "full")


@router.patch("/{image_id}", operation_id="update_image", response_model=PatternDetail)
def patch_image(
    image_id: int,
    body: ImageUpdate,
    request: Request,
    conn: Annotated[sqlite3.Connection, Depends(get_db)],
) -> PatternDetail:
    with rejections_as_api_errors():
        pattern_id = set_photo_hidden(conn, request.app.state.paths, image_id, body.is_hidden)
    return present_pattern_detail(conn, pattern_id, load_settings(conn))
