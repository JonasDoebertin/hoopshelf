import logging
import os
import re
import shutil
import sqlite3
from pathlib import Path

from hoopshelf.paths import Paths

MAX_TITLE_PART_LENGTH = 80
FALLBACK_TITLE = "Pattern"
ORIGINAL_ZIP_MODE = 0o444

_FORBIDDEN_CHARACTERS = re.compile(r'[/\\:*?"<>|\x00-\x1f\x7f]')
_WHITESPACE = re.compile(r"\s+")
_PADDING = " ."

logger = logging.getLogger(__name__)


def pattern_folder_name(title: str, pattern_id: int) -> str:
    spaced = _FORBIDDEN_CHARACTERS.sub(" ", title)
    collapsed = _WHITESPACE.sub(" ", spaced).strip(_PADDING)
    title_part = collapsed[:MAX_TITLE_PART_LENGTH].rstrip(_PADDING) or FALLBACK_TITLE
    return f"{title_part} ({pattern_id})"


def finalize_pattern_folder(paths: Paths, job_id: str, folder_name: str, zip_name: str) -> None:
    _require_plain_component(folder_name)
    _require_plain_component(zip_name)
    original = paths.pattern_original_dir(folder_name) / zip_name
    _move_if_present(paths.incoming_zip(job_id), original)
    if original.exists():
        original.chmod(ORIGINAL_ZIP_MODE)
    _move_if_present(paths.incoming_unpack_dir(job_id), paths.pattern_files_dir(folder_name))


def rename_pattern_folder(paths: Paths, old_name: str, new_name: str) -> None:
    _require_plain_component(old_name)
    _require_plain_component(new_name)
    target = paths.pattern_dir(new_name)
    if target.exists():
        raise FileExistsError(f"Pattern folder already exists: {new_name}")
    os.rename(paths.pattern_dir(old_name), target)


def delete_pattern_folder(paths: Paths, folder_name: str, pattern_id: int) -> None:
    _require_plain_component(folder_name)
    for directory in (paths.pattern_dir(folder_name), paths.pattern_previews_dir(pattern_id)):
        if directory.is_dir():
            shutil.rmtree(directory)


def reconcile_folders(paths: Paths, conn: sqlite3.Connection) -> None:
    _relink_moved_folders(paths, conn)
    _remove_orphaned_staging(paths, conn)


def _move_if_present(source: Path, target: Path) -> None:
    if not source.exists():
        return
    if target.exists():
        raise FileExistsError(f"Refusing to overwrite {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    os.rename(source, target)


def is_plain_component(name: str) -> bool:
    """Whether the name can be used as one file or folder name inside the library."""
    return bool(name) and not name.startswith(".") and not re.search(r"[/\\\x00]", name)


def _require_plain_component(name: str) -> None:
    if not is_plain_component(name):
        raise ValueError(f"Not a plain name: {name!r}")


def _relink_moved_folders(paths: Paths, conn: sqlite3.Connection) -> None:
    rows = conn.execute("SELECT id, folder_name FROM patterns").fetchall()
    for pattern_id, folder_name in rows:
        if paths.pattern_dir(folder_name).is_dir():
            continue
        suffix = f" ({pattern_id})"
        candidates = [
            entry.name
            for entry in paths.library_dir.iterdir()
            if entry.is_dir() and entry.name.endswith(suffix)
        ]
        if len(candidates) != 1:
            logger.warning(
                "Folder %r of pattern %d is missing and %d candidates were found",
                folder_name,
                pattern_id,
                len(candidates),
            )
            continue
        conn.execute(
            "UPDATE patterns SET folder_name = ? WHERE id = ?", (candidates[0], pattern_id)
        )


def _remove_orphaned_staging(paths: Paths, conn: sqlite3.Connection) -> None:
    active_jobs = {
        job_id
        for (job_id,) in conn.execute("SELECT id FROM jobs WHERE state IN ('queued', 'running')")
    }
    if not paths.incoming_dir.is_dir():
        return
    for entry in paths.incoming_dir.iterdir():
        if _job_id_of_staged_entry(entry.name) in active_jobs:
            continue
        if entry.is_dir() and not entry.is_symlink():
            shutil.rmtree(entry)
        else:
            entry.unlink()


def _job_id_of_staged_entry(name: str) -> str:
    for suffix in (".zip.part", ".zip"):
        if name.endswith(suffix):
            return name.removesuffix(suffix)
    return name
