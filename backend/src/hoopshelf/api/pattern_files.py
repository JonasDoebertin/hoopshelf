import logging
from contextlib import closing
from uuid import uuid4

import anyio.to_thread
from fastapi import APIRouter, Request
from fastapi.responses import Response
from starlette.requests import ClientDisconnect

from hoopshelf.api.corrections import rejections_as_api_errors
from hoopshelf.api.errors import ApiError
from hoopshelf.api.presenters import present_pattern_detail
from hoopshelf.api.receiving import receive_body, refuse_declared_length_above
from hoopshelf.api.schemas import PatternDetail
from hoopshelf.db.connection import connect
from hoopshelf.ingest.pattern_files import ReceivedFile, add_file, addable_name
from hoopshelf.paths import Paths
from hoopshelf.settings.store import load_settings

router = APIRouter(prefix="/api/patterns")
logger = logging.getLogger(__name__)

FILE_REQUEST_BODY = {
    "requestBody": {
        "required": True,
        "content": {"application/octet-stream": {"schema": {"type": "string", "format": "binary"}}},
    }
}


@router.post(
    "/{pattern_id}/files",
    operation_id="add_pattern_file",
    status_code=201,
    response_model=PatternDetail,
    openapi_extra=FILE_REQUEST_BODY,
)
async def add_pattern_file(
    pattern_id: int, request: Request, filename: str, only_photos: bool = False
) -> PatternDetail | Response:
    """Add one file to the pattern. A picture becomes a photo of it."""
    max_bytes: int = request.app.state.config.max_upload_bytes
    with rejections_as_api_errors():
        name = addable_name(filename, only_photos=only_photos)
    refuse_declared_length_above(request, max_bytes)
    paths: Paths = request.app.state.paths
    part = paths.incoming_part(uuid4().hex)
    try:
        size_bytes, sha256 = await receive_body(request, part, max_bytes)
        if size_bytes == 0:
            raise ApiError(400, "empty_upload")
        received = ReceivedFile(part, name, size_bytes, sha256)
        return await anyio.to_thread.run_sync(_add, paths, pattern_id, received)
    except ClientDisconnect:
        logger.info("A file for pattern %d was cancelled by the client", pattern_id)
        return Response(status_code=400)
    finally:
        part.unlink(missing_ok=True)


def _add(paths: Paths, pattern_id: int, received: ReceivedFile) -> PatternDetail:
    with closing(connect(paths.db_file)) as conn:
        with rejections_as_api_errors():
            add_file(conn, paths, pattern_id, received)
        return present_pattern_detail(conn, pattern_id, load_settings(conn))
