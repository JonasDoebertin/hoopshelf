"""Receives a file as the raw body of a request and streams it to disk."""

import hashlib
from pathlib import Path

import anyio.to_thread
from fastapi import Request

from hoopshelf.api.errors import ApiError
from hoopshelf.disk import write_to_disk

BYTES_PER_MB = 1024 * 1024


def refuse_declared_length_above(request: Request, max_bytes: int) -> None:
    declared_length = request.headers.get("content-length", "")
    if declared_length.isascii() and declared_length.isdigit() and int(declared_length) > max_bytes:
        raise _upload_too_large(max_bytes)


async def receive_body(request: Request, part: Path, max_bytes: int) -> tuple[int, str]:
    """Returns the size and the SHA-256 checksum of the body, or raises once it is too large."""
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
        await anyio.to_thread.run_sync(write_to_disk, file)
    finally:
        file.close()
    return size_bytes, digest.hexdigest()


def _upload_too_large(max_bytes: int) -> ApiError:
    return ApiError(413, "upload_too_large", {"max_mb": max_bytes // BYTES_PER_MB})
