import sqlite3
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse

from hoopshelf.api.deps import get_db
from hoopshelf.api.errors import ApiError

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
