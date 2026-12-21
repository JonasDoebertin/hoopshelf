import logging
import os
import re
import shutil
import sqlite3
from pathlib import Path

from hoopshelf.paths import Paths

MAX_TITLE_PART_LENGTH = 80
MAX_COMPONENT_BYTES = 200
FALLBACK_TITLE = "Pattern"
ORIGINAL_ZIP_MODE = 0o444

_FORBIDDEN_CHARACTERS = re.compile(r'[/\\:*?"<>|\x00-\x1f\x7f]')
_WHITESPACE = re.compile(r"\s+")
_PADDING = " ."
_PART_SUFFIX = ".zip.part"
_PATTERN_ID_SUFFIX = re.compile(r" \(([0-9]+)\)\Z")
_PREVIEWS_FOLDER_NAME = re.compile(r"[0-9]+")
_PATTERN_FOLDER_ENTRIES = frozenset({"original", "files"})

logger = logging.getLogger(__name__)


def pattern_folder_name(title: str, pattern_id: int) -> str:
    suffix = f" ({pattern_id})"
    spaced = _FORBIDDEN_CHARACTERS.sub(" ", title)
    collapsed = _WHITESPACE.sub(" ", spaced).strip(_PADDING)
    shortened = _cut_to_bytes(
        collapsed[:MAX_TITLE_PART_LENGTH], MAX_COMPONENT_BYTES - len(suffix.encode())
    )
    title_part = shortened.rstrip(_PADDING) or FALLBACK_TITLE
    return f"{title_part}{suffix}"


def _cut_to_bytes(text: str, max_bytes: int) -> str:
    return text.encode()[:max_bytes].decode(errors="ignore")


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
    source = paths.pattern_dir(old_name)
    target = paths.pattern_dir(new_name)
    if target.exists() and not os.path.samefile(source, target):
        raise FileExistsError(f"Pattern folder already exists: {new_name}")
    os.rename(source, target)


def delete_pattern_folder(paths: Paths, folder_name: str, pattern_id: int) -> None:
    _require_plain_component(folder_name)
    for directory in (paths.pattern_dir(folder_name), paths.pattern_previews_dir(pattern_id)):
        if directory.is_dir():
            shutil.rmtree(directory)


def reconcile_folders(paths: Paths, conn: sqlite3.Connection) -> None:
    _relink_moved_folders(paths, conn)
    unfinished = _finish_staging_of_patterns(paths, conn)
    _remove_orphaned_staging(paths, conn, keep=unfinished)
    _remove_folders_of_deleted_patterns(paths, conn)
    _remove_previews_of_deleted_patterns(paths, conn)


def staged_job_ids(paths: Paths) -> set[str]:
    """Jobs whose ZIP or unpacked files wait in the incoming folder."""
    if not paths.incoming_dir.is_dir():
        return set()
    return {
        _job_id_of_staged_entry(entry.name)
        for entry in paths.incoming_dir.iterdir()
        if not entry.name.endswith(_PART_SUFFIX)
    }


def _move_if_present(source: Path, target: Path) -> None:
    if not source.exists():
        return
    if target.exists():
        raise FileExistsError(f"Refusing to overwrite {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    os.rename(source, target)


def is_plain_component(name: str) -> bool:
    """Whether the name can be used as one file or folder name inside the library."""
    return (
        bool(name)
        and not name.startswith(".")
        and not re.search(r"[/\\\x00]", name)
        and len(name.encode(errors="surrogatepass")) <= MAX_COMPONENT_BYTES
    )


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


def _finish_staging_of_patterns(paths: Paths, conn: sqlite3.Connection) -> set[str]:
    """Move staged uploads into the folders of the patterns that refer to them.

    Returns the jobs whose staging could not be moved; it must not be deleted.
    """
    rows = conn.execute(
        "SELECT jobs.id, patterns.folder_name, patterns.zip_name"
        " FROM jobs JOIN patterns ON patterns.id = jobs.pattern_id"
    ).fetchall()
    unfinished = set()
    for job_id, folder_name, zip_name in rows:
        try:
            finalize_pattern_folder(paths, job_id, folder_name, zip_name)
        except OSError, ValueError:
            logger.warning(
                "Staged upload of job %s could not be moved into %r",
                job_id,
                folder_name,
                exc_info=True,
            )
            unfinished.add(job_id)
    return unfinished


def _remove_orphaned_staging(paths: Paths, conn: sqlite3.Connection, keep: set[str]) -> None:
    kept_jobs = keep | {
        job_id
        for (job_id,) in conn.execute("SELECT id FROM jobs WHERE state IN ('queued', 'running')")
    }
    if not paths.incoming_dir.is_dir():
        return
    for entry in paths.incoming_dir.iterdir():
        if _job_id_of_staged_entry(entry.name) in kept_jobs:
            continue
        if entry.is_dir() and not entry.is_symlink():
            shutil.rmtree(entry)
        else:
            entry.unlink()


def _remove_folders_of_deleted_patterns(paths: Paths, conn: sqlite3.Connection) -> None:
    """Remove library folders a deletion left behind when it stopped after its commit.

    A folder only counts as left behind when its name carries the id of a pattern that
    existed and was deleted, and it holds nothing but what Hoopshelf put there.
    """
    existing_ids = _pattern_ids(conn)
    highest_used_id = _highest_used_pattern_id(conn)
    for entry in paths.library_dir.iterdir():
        match = _PATTERN_ID_SUFFIX.search(entry.name)
        if match is None or entry.name.startswith(".") or entry.is_symlink() or not entry.is_dir():
            continue
        pattern_id = int(match.group(1))
        if pattern_id in existing_ids or pattern_id > highest_used_id:
            continue
        if {child.name for child in entry.iterdir()} <= _PATTERN_FOLDER_ENTRIES:
            logger.info("Removing folder %r of deleted pattern %d", entry.name, pattern_id)
            shutil.rmtree(entry)


def _remove_previews_of_deleted_patterns(paths: Paths, conn: sqlite3.Connection) -> None:
    if not paths.previews_dir.is_dir():
        return
    existing_ids = _pattern_ids(conn)
    for entry in paths.previews_dir.iterdir():
        if (
            _PREVIEWS_FOLDER_NAME.fullmatch(entry.name)
            and int(entry.name) not in existing_ids
            and entry.is_dir()
            and not entry.is_symlink()
        ):
            shutil.rmtree(entry)


def _pattern_ids(conn: sqlite3.Connection) -> set[int]:
    return {pattern_id for (pattern_id,) in conn.execute("SELECT id FROM patterns")}


def _highest_used_pattern_id(conn: sqlite3.Connection) -> int:
    row = conn.execute("SELECT seq FROM sqlite_sequence WHERE name = 'patterns'").fetchone()
    return 0 if row is None else row[0]


def _job_id_of_staged_entry(name: str) -> str:
    for suffix in (_PART_SUFFIX, ".zip"):
        if name.endswith(suffix):
            return name.removesuffix(suffix)
    return name
