import re
import shutil
import sqlite3
import unicodedata
import zipfile
from collections.abc import Iterable, Sequence
from pathlib import Path, PurePosixPath

from hoopshelf.db.patterns import list_design_files, list_designs, path_order_key
from hoopshelf.ingest.zipnames import (
    numbered_component,
    replace_path_separators,
    sanitize_component,
)
from hoopshelf.paths import Paths

FALLBACK_ARCHIVE_TITLE = "Pattern"
_NON_ALPHANUMERIC_RUNS = re.compile(r"[\W_]+")


def download_file_name(title: str, fmt: str) -> str:
    composed = unicodedata.normalize("NFC", title)
    words = [word for word in _NON_ALPHANUMERIC_RUNS.split(composed) if word]
    return f"{'-'.join(words) or FALLBACK_ARCHIVE_TITLE}_{fmt}.zip"


def own_file_name(file: sqlite3.Row) -> str:
    """The name the file had in the uploaded ZIP."""
    return PurePosixPath(file["original_path"]).name


def design_file_names(conn: sqlite3.Connection, pattern_id: int) -> dict[int, str]:
    """The download name of every file that belongs to a design, by file id.

    The names are unique within the pattern, so a file has the same name on its own and in the
    archive of its format.
    """
    file_ids = []
    names = []
    for design in list_designs(conn, pattern_id):
        for file in sorted(list_design_files(conn, design["id"]), key=_file_order):
            file_ids.append(file["id"])
            names.append(design_file_name(design["name"], own_file_name(file)))
    return dict(zip(file_ids, unique_file_names(names), strict=True))


def design_file_name(design_name: str, own_name: str) -> str:
    """The design's name with the extension of the file, or the file's own name without either."""
    stem = replace_path_separators(design_name).strip(". ")
    extension = PurePosixPath(own_name).suffix
    if not stem or not extension:
        return own_name
    return sanitize_component(f"{stem}{extension}")


def unique_file_names(names: Iterable[str]) -> list[str]:
    """Number repeated names, ignoring case because the files are stored on any file system."""
    taken: set[str] = set()
    unique = []
    for name in names:
        candidate = name
        counter = 2
        while candidate.casefold() in taken:
            candidate = numbered_component(name, counter)
            counter += 1
        taken.add(candidate.casefold())
        unique.append(candidate)
    return unique


def write_format_archive(files: Sequence[tuple[str, Path]], target: Path) -> int:
    """Files dated before 1980, which ZIP cannot hold, get its earliest date."""
    with zipfile.ZipFile(
        target, "w", compression=zipfile.ZIP_DEFLATED, strict_timestamps=False
    ) as archive:
        for name, source in files:
            archive.write(source, arcname=name)
    return len(files)


def remove_leftover_archives(paths: Paths) -> None:
    shutil.rmtree(paths.outgoing_dir, ignore_errors=True)
    paths.outgoing_dir.mkdir(parents=True, exist_ok=True)


def _file_order(file: sqlite3.Row) -> tuple:
    return path_order_key(file["stored_path"]), file["id"]
