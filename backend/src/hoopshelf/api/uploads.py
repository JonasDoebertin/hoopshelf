import hashlib
import logging
import os
import sqlite3
import unicodedata
import zipfile
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, BinaryIO
from uuid import uuid4

import anyio.to_thread
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, Response
from starlette.requests import ClientDisconnect

from hoopshelf.ai.job import ai_config_from
from hoopshelf.api.deps import get_db
from hoopshelf.api.errors import ApiError
from hoopshelf.api.presenters import present_job, present_pattern_summaries
from hoopshelf.api.schemas import JobOut, UploadAccepted, UploadDuplicate, UploadList
from hoopshelf.db.connection import connect, transaction
from hoopshelf.db.jobs import (
    AI_STEP,
    STEP_KEYS,
    create_job,
    find_active_job_by_zip,
    get_job,
    list_active_jobs,
)
from hoopshelf.ingest.duplicates import find_known_zip
from hoopshelf.ingest.library import is_plain_component
from hoopshelf.ingest.pipeline import FALLBACK_ZIP_NAME
from hoopshelf.ingest.zipnames import sanitize_component
from hoopshelf.jobs.worker import Worker
from hoopshelf.paths import Paths
from hoopshelf.settings.store import load_settings

router = APIRouter(prefix="/api/uploads")
logger = logging.getLogger(__name__)

ZIP_SUFFIX = ".zip"
BYTES_PER_MB = 1024 * 1024
INGEST_STEP_KEYS = tuple(key for key in STEP_KEYS if key != AI_STEP)
ZIP_REQUEST_BODY = {
    "requestBody": {
        "required": True,
        "content": {"application/zip": {"schema": {"type": "string", "format": "binary"}}},
    }
}

UploadOutcome = UploadAccepted | UploadDuplicate


@dataclass(frozen=True)
class _ReceivedUpload:
    job_id: str
    filename: str
    part: Path
    size_bytes: int
    sha256: str


def upload_filename(filename: str) -> str:
    """Check that the name is a ZIP name and turn it into one safe to store."""
    if not filename.lower().endswith(ZIP_SUFFIX):
        raise ApiError(400, "not_a_zip")
    name = sanitize_component(unicodedata.normalize("NFC", filename)).lstrip(". ")
    if name.lower().endswith(ZIP_SUFFIX) and is_plain_component(name):
        return name
    return FALLBACK_ZIP_NAME


@router.post(
    "",
    operation_id="create_upload",
    status_code=202,
    response_model=UploadAccepted,
    responses={200: {"model": UploadDuplicate, "description": "The archive is already a pattern."}},
    openapi_extra=ZIP_REQUEST_BODY,
)
async def create_upload(request: Request, filename: str) -> UploadAccepted | Response:
    stored_name = upload_filename(filename)
    max_bytes: int = request.app.state.config.max_upload_bytes
    declared_length = request.headers.get("content-length", "")
    if declared_length.isascii() and declared_length.isdigit() and int(declared_length) > max_bytes:
        raise _upload_too_large(max_bytes)
    paths: Paths = request.app.state.paths
    job_id = uuid4().hex
    part = paths.incoming_part(job_id)
    try:
        size_bytes, sha256 = await _receive_body(request, part, max_bytes)
        received = _ReceivedUpload(job_id, stored_name, part, size_bytes, sha256)
        outcome = await anyio.to_thread.run_sync(
            _register_upload, paths, request.app.state.worker, received
        )
    except ClientDisconnect:
        logger.info("Upload %s was cancelled by the client", job_id)
        return Response(status_code=400)
    finally:
        part.unlink(missing_ok=True)
    if isinstance(outcome, UploadDuplicate):
        return JSONResponse(outcome.model_dump(mode="json"))
    return outcome


@router.get("", operation_id="list_uploads", response_model=UploadList)
def list_uploads(conn: Annotated[sqlite3.Connection, Depends(get_db)]) -> UploadList:
    return UploadList(jobs=[present_job(job) for job in list_active_jobs(conn)])


@router.get("/{job_id}", operation_id="get_upload", response_model=JobOut)
def get_upload(job_id: str, conn: Annotated[sqlite3.Connection, Depends(get_db)]) -> JobOut:
    job = get_job(conn, job_id)
    if job is None:
        raise ApiError(404, "job_not_found")
    return present_job(job)


def _upload_too_large(max_bytes: int) -> ApiError:
    return ApiError(413, "upload_too_large", {"max_mb": max_bytes // BYTES_PER_MB})


async def _receive_body(request: Request, part: Path, max_bytes: int) -> tuple[int, str]:
    digest = hashlib.sha256()
    size_bytes = 0
    file = await anyio.to_thread.run_sync(part.open, "wb")

    def write(chunk: bytes) -> None:
        file.write(chunk)
        digest.update(chunk)

    try:
        async for chunk in request.stream():
            size_bytes += len(chunk)
            if size_bytes > max_bytes:
                raise _upload_too_large(max_bytes)
            await anyio.to_thread.run_sync(write, chunk)
        await anyio.to_thread.run_sync(_write_to_disk, file)
    finally:
        file.close()
    return size_bytes, digest.hexdigest()


def _write_to_disk(file: BinaryIO) -> None:
    file.flush()
    os.fsync(file.fileno())


def _write_folder_to_disk(folder: Path) -> None:
    descriptor = os.open(folder, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _register_upload(paths: Paths, worker: Worker, upload: _ReceivedUpload) -> UploadOutcome:
    if upload.size_bytes == 0:
        raise ApiError(400, "empty_upload")
    if not zipfile.is_zipfile(upload.part):
        raise ApiError(400, "not_a_zip")
    staged_zip = paths.incoming_zip(upload.job_id)
    with closing(connect(paths.db_file)) as conn:
        try:
            with transaction(conn):
                earlier = _earlier_upload(conn, upload.sha256)
                if earlier is not None:
                    return earlier
                upload.part.rename(staged_zip)
                _write_folder_to_disk(staged_zip.parent)
                job = create_job(
                    conn,
                    job_id=upload.job_id,
                    kind="ingest",
                    step_keys=_ingest_step_keys(conn),
                    done_step_keys=("uploading",),
                    filename=upload.filename,
                    size_bytes=upload.size_bytes,
                    zip_sha256=upload.sha256,
                )
        except BaseException:
            staged_zip.unlink(missing_ok=True)
            raise
    worker.wake()
    return UploadAccepted(outcome="accepted", job=present_job(job))


def _ingest_step_keys(conn: sqlite3.Connection) -> tuple[str, ...]:
    if ai_config_from(load_settings(conn)) is None:
        return INGEST_STEP_KEYS
    return (*INGEST_STEP_KEYS, AI_STEP)


def _earlier_upload(conn: sqlite3.Connection, zip_sha256: str) -> UploadOutcome | None:
    known = find_known_zip(conn, zip_sha256)
    if known is not None:
        existing = present_pattern_summaries(conn, known.pattern_ids, load_settings(conn))
        return UploadDuplicate(
            outcome="duplicate_zip", uploaded_at=known.uploaded_at, existing=existing
        )
    active_job = find_active_job_by_zip(conn, zip_sha256)
    if active_job is not None:
        return UploadAccepted(outcome="accepted", job=present_job(active_job))
    return None
