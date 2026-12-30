"""Answers with a ZIP that is built for one download and removed after it."""

import sqlite3
import uuid
from collections.abc import Iterable, Sequence
from pathlib import Path

from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from hoopshelf.api.errors import ApiError
from hoopshelf.ingest.companions import is_companion
from hoopshelf.ingest.export import write_format_archive
from hoopshelf.paths import Paths


def contained_file(resolved_dir: Path, relative_path: str) -> Path:
    path = (resolved_dir / relative_path).resolve()
    if not path.is_relative_to(resolved_dir) or not path.is_file():
        raise ApiError(404, "file_not_found")
    return path


def stored_entries(
    resolved_dir: Path, files: Iterable[tuple[str, sqlite3.Row]]
) -> list[tuple[str, Path]]:
    """The files with their places on disk; a missing companion does not hold back its EXP."""
    entries = []
    for name, file in files:
        try:
            entries.append((name, contained_file(resolved_dir, file["stored_path"])))
        except ApiError:
            if not is_companion(file):
                raise
    if not entries:
        raise ApiError(404, "file_not_found")
    return entries


def archive_response(
    paths: Paths, entries: Sequence[tuple[str, Path]], file_name: str
) -> FileResponse:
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
        filename=file_name,
        background=BackgroundTask(archive.unlink, missing_ok=True),
    )
