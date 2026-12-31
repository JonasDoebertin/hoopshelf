import re
import shutil
import sqlite3
import unicodedata
import zipfile
from collections.abc import Iterable, Sequence
from pathlib import Path, PurePosixPath

from hoopshelf.db.patterns import list_design_files, list_designs, list_files, path_order_key
from hoopshelf.ingest.companions import EXP, companions_by_exp, companions_of, is_companion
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
    """The name someone gave the file, or the one it had in the uploaded ZIP."""
    if file["is_renamed"]:
        return file["name"]
    return PurePosixPath(file["original_path"]).name


def design_file_names(conn: sqlite3.Connection, pattern_id: int) -> dict[int, str]:
    """The download name of every file that belongs to a design, by file id.

    The names are unique within the pattern, so a file has the same name on its own and in the
    archive of its format. A companion always carries the name of its EXP. An instruction keeps
    its own name and is not among them.
    """
    files = list_files(conn, pattern_id)
    exp_of_companion = {
        companion["id"]: exp_id
        for exp_id, companions in companions_by_exp(files).items()
        for companion in companions
    }
    names: dict[int, str] = {}
    lone_companion_names: dict[int, str] = {}
    companions_in_order = []
    for design in list_designs(conn, pattern_id):
        for file in sorted(list_design_files(conn, design["id"]), key=_file_order):
            if file["kind"] == "instruction":
                continue
            if file["id"] in exp_of_companion:
                companions_in_order.append(file)
            else:
                group = lone_companion_names if is_companion(file) else names
                group[file["id"]] = design_file_name(design["name"], own_file_name(file))
    names = _unique_by_id(names)
    companion_names = {
        file["id"]: _name_like_exp(names[exp_of_companion[file["id"]]], own_file_name(file))
        for file in companions_in_order
    }
    return _unique_by_id(names | companion_names | lone_companion_names)


def _unique_by_id(names: dict[int, str]) -> dict[int, str]:
    return dict(zip(names, unique_file_names(names.values()), strict=True))


def _name_like_exp(exp_name: str, own_name: str) -> str:
    return f"{PurePosixPath(exp_name).stem}{PurePosixPath(own_name).suffix}"


def format_archive_files(
    conn: sqlite3.Connection, pattern_id: int, code: str
) -> list[tuple[str, sqlite3.Row]]:
    """The files of a format under their download names, each EXP followed by its companions."""
    all_files = list_files(conn, pattern_id)
    files = {file["id"]: file for file in all_files}
    companions = companions_by_exp(all_files)
    names = design_file_names(conn, pattern_id)
    return [
        (names[member["id"]], member)
        for file in (files[file_id] for file_id in names)
        if file["kind"] == "embroidery" and file["format"] == code
        for member in (file, *companions.get(file["id"], ()))
    ]


def single_download_files(
    conn: sqlite3.Connection, file: sqlite3.Row
) -> list[tuple[str, sqlite3.Row]]:
    """The file under its download name; an EXP is followed by the companions it needs."""
    names = design_file_names(conn, file["pattern_id"])
    return [
        (names.get(member["id"]) or own_file_name(member), member)
        for member in (file, *companions_of(conn, file))
    ]


def companion_archive_names(conn: sqlite3.Connection, pattern_id: int) -> dict[int, str]:
    """The name of the ZIP an EXP with companions is downloaded as, by the file id of the EXP."""
    files = list_files(conn, pattern_id)
    companions = companions_by_exp(files)
    if not companions:
        return {}
    names = design_file_names(conn, pattern_id)
    return {
        file["id"]: download_file_name(
            PurePosixPath(names.get(file["id"]) or own_file_name(file)).stem, EXP
        )
        for file in files
        if file["id"] in companions
    }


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
