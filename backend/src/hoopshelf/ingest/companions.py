"""The companion files that BERNINA machines read together with an EXP file.

`fox.inf` holds the thread colors of `fox.exp`, and `fox.bmp` the small picture the machine
shows. They belong to the design of their EXP, but they are no embroidery formats themselves.
"""

import sqlite3
import unicodedata
from collections import defaultdict
from collections.abc import Hashable, Iterable
from pathlib import PurePosixPath

from hoopshelf.db.patterns import list_files
from hoopshelf.ingest.grouping import stem_key

EXP = "EXP"
_THREAD_COLORS = "inf"
_MACHINE_PICTURE = "bmp"
_COMPANION_EXTENSIONS = frozenset({_THREAD_COLORS, _MACHINE_PICTURE})


def is_companion(file: sqlite3.Row) -> bool:
    return file["kind"] == "other" and _extension(file["name"]) in _COMPANION_EXTENSIONS


def format_of_other_file(name: str) -> str | None:
    """Other files carry their extension as format while they belong to a design."""
    return _extension(name).upper() or None


class DesignsByFileName[Design: Hashable]:
    """Finds the one design that has a file of the same name in the same ZIP."""

    def __init__(self, files: Iterable[tuple[str, Design]]) -> None:
        self._by_path: dict[tuple[str, str], set[Design]] = defaultdict(set)
        self._by_stem: dict[str, set[Design]] = defaultdict(set)
        for original_path, design in files:
            self._by_path[_path_key(original_path)].add(design)
            self._by_stem[_path_key(original_path)[1]].add(design)

    def in_same_folder(self, original_path: str) -> Design | None:
        return _only(self._by_path.get(_path_key(original_path), ()))

    def in_any_folder(self, original_path: str) -> Design | None:
        """Prefers the same folder; the others count for ZIPs with one folder per format."""
        same_folder = self.in_same_folder(original_path)
        if same_folder is not None:
            return same_folder
        return _only(self._by_stem.get(_path_key(original_path)[1], ()))


def design_of_companion[Design: Hashable](
    exp_files: DesignsByFileName[Design], original_path: str
) -> Design | None:
    """A BMP in another folder than the EXP may well be a photo, so it has to be next to it."""
    extension = _extension(original_path)
    if extension == _THREAD_COLORS:
        return exp_files.in_any_folder(original_path)
    if extension == _MACHINE_PICTURE:
        return exp_files.in_same_folder(original_path)
    return None


def companions_by_exp(files: Iterable[sqlite3.Row]) -> dict[int, list[sqlite3.Row]]:
    """The companions of each EXP by its file id, among files of one pattern.

    Pairs are made within a design. Files without a design make pairs too, but only by equal
    names in one ZIP; in a design, a companion someone moved in belongs to the only EXP.
    """
    files_of_design: dict[int | None, list[sqlite3.Row]] = defaultdict(list)
    for file in files:
        files_of_design[file["design_id"]].append(file)
    companions: dict[int, list[sqlite3.Row]] = defaultdict(list)
    for members in files_of_design.values():
        exp_files = [file for file in members if _is_exp(file)]
        for file in sorted(members, key=lambda file: file["original_path"].casefold()):
            exp = _exp_of(file, exp_files) if is_companion(file) else None
            if exp is not None:
                companions[exp["id"]].append(file)
    return dict(companions)


def companions_of(conn: sqlite3.Connection, file: sqlite3.Row) -> list[sqlite3.Row]:
    """The files that belong to an EXP and follow it; none for any other file."""
    if not _is_exp(file):
        return []
    return companions_by_exp(list_files(conn, file["pattern_id"])).get(file["id"], [])


def _exp_of(companion: sqlite3.Row, exp_files: list[sqlite3.Row]) -> sqlite3.Row | None:
    folder, stem = _path_key(companion["original_path"])
    same_stem = [exp for exp in exp_files if _path_key(exp["original_path"])[1] == stem]
    same_zip = [exp for exp in same_stem if exp["zip_sha256"] == companion["zip_sha256"]]
    same_folder = [exp for exp in same_zip if _path_key(exp["original_path"])[0] == folder]
    choices = [same_folder, same_zip]
    if companion["design_id"] is not None:
        choices += [same_stem, exp_files]
    return next((choice[0] for choice in choices if len(choice) == 1), None)


def _is_exp(file: sqlite3.Row) -> bool:
    return file["kind"] == "embroidery" and file["format"] == EXP


def _path_key(original_path: str) -> tuple[str, str]:
    path = PurePosixPath(original_path)
    return unicodedata.normalize("NFC", str(path.parent)).casefold(), stem_key(path)


def _extension(name: str) -> str:
    return PurePosixPath(name).suffix.removeprefix(".").lower()


def _only[Item](items: Iterable[Item]) -> Item | None:
    found = list(items)
    return found[0] if len(found) == 1 else None
