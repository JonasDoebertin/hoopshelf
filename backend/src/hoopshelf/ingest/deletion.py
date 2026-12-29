"""Deleting a whole pattern: its rows first, then its folder and previews."""

import logging
import shutil
import sqlite3
from dataclasses import dataclass

from hoopshelf.db.connection import transaction
from hoopshelf.db.jobs import fail_job, list_active_jobs_of_pattern
from hoopshelf.db.patterns import (
    add_folder_tombstone,
    delete_pattern_rows,
    remove_folder_tombstone,
)
from hoopshelf.ingest.library import delete_pattern_folder, is_plain_component
from hoopshelf.paths import Paths

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DeletedPattern:
    pattern_id: int
    folder_name: str
    had_active_jobs: bool


def delete_rows(conn: sqlite3.Connection, pattern: sqlite3.Row) -> DeletedPattern:
    """Runs inside the caller's transaction; a tombstone marks the folder until it is gone."""
    pattern_id, folder_name = pattern["id"], pattern["folder_name"]
    active_jobs = list_active_jobs_of_pattern(conn, pattern_id)
    for job in active_jobs:
        fail_job(conn, job.id, "discarded")
    delete_pattern_rows(conn, pattern_id)
    if is_plain_component(folder_name):
        add_folder_tombstone(conn, folder_name)
    return DeletedPattern(pattern_id, folder_name, bool(active_jobs))


def delete_from_disk(conn: sqlite3.Connection, paths: Paths, deleted: DeletedPattern) -> None:
    """Runs after the commit; what cannot be removed now goes at the next start."""
    removed = _remove_from_disk(paths, deleted)
    if removed and not deleted.had_active_jobs and is_plain_component(deleted.folder_name):
        forget_tombstone(conn, deleted.folder_name)


def forget_tombstone(conn: sqlite3.Connection, folder_name: str) -> None:
    """The pattern is gone either way; a tombstone left behind is cleared at the next start."""
    try:
        with transaction(conn):
            remove_folder_tombstone(conn, folder_name)
    except sqlite3.Error:
        logger.warning(
            "The tombstone of folder %r stays until the next start", folder_name, exc_info=True
        )


def _remove_from_disk(paths: Paths, deleted: DeletedPattern) -> bool:
    try:
        if is_plain_component(deleted.folder_name):
            delete_pattern_folder(paths, deleted.folder_name, deleted.pattern_id)
        else:
            shutil.rmtree(paths.pattern_previews_dir(deleted.pattern_id), ignore_errors=True)
    except OSError:
        logger.warning(
            "Files of deleted pattern %d stay on disk until the next start",
            deleted.pattern_id,
            exc_info=True,
        )
        return False
    return True
