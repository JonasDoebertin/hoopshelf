"""Which design an instruction belongs to.

Shops often add a document for every design, with its size, colors and stitch order, next to the
instructions for the whole pattern. It has the name of the design or lies in the folder of it.
"""

import sqlite3
import unicodedata
from collections import defaultdict
from collections.abc import Hashable, Iterable, Sequence
from pathlib import PurePosixPath

from hoopshelf.ingest.companions import DesignsByFileName


class DesignsByFolder[Design: Hashable]:
    """Finds the one design whose files lie in a folder or below it."""

    def __init__(self, files: Iterable[tuple[str, Design]]) -> None:
        self._designs: dict[PurePosixPath, set[Design]] = defaultdict(set)
        for original_path, design in files:
            for folder in _folders_of(original_path):
                self._designs[folder].add(design)

    def only_one_around(self, original_path: str) -> Design | None:
        designs = self._designs.get(_folders_of(original_path)[0], set())
        return next(iter(designs)) if len(designs) == 1 else None


class DesignOfInstruction[Design: Hashable]:
    """Sorts the instructions of one ZIP, given its embroidery files and their designs."""

    def __init__(self, embroidery_files: Iterable[tuple[str, Design]]) -> None:
        files = list(embroidery_files)
        self._by_name = DesignsByFileName(files)
        self._by_folder = DesignsByFolder(files)

    def find(self, original_path: str) -> Design | None:
        design = self._by_name.in_any_folder(original_path)
        return design if design is not None else self._by_folder.only_one_around(original_path)


def instructions_of_pattern(
    files: Iterable[sqlite3.Row], designs: Sequence[sqlite3.Row]
) -> list[sqlite3.Row]:
    """The instructions for all designs; with a single design, its own are for the pattern too."""
    return [
        file
        for file in files
        if file["kind"] == "instruction" and (file["design_id"] is None or len(designs) == 1)
    ]


def _folders_of(original_path: str) -> Sequence[PurePosixPath]:
    """The folder of a file and the folders around it, the innermost first."""
    return PurePosixPath(unicodedata.normalize("NFC", original_path).casefold()).parents
