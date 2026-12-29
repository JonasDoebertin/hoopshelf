from collections import defaultdict
from pathlib import PurePosixPath

from hoopshelf.ingest.zipnames import numbered_component


class FolderNames:
    """Names in use per stored folder, compared without case so no file overwrites another.

    Folders of nested archives are never shared with plain entries of the same name.
    """

    def __init__(self) -> None:
        self._taken: defaultdict[PurePosixPath, set[str]] = defaultdict(set)
        self._entry_folders: defaultdict[PurePosixPath, dict[str, str]] = defaultdict(dict)

    def claim_file(self, base: PurePosixPath, relative: PurePosixPath) -> PurePosixPath:
        folder = base
        for part in relative.parent.parts:
            folder = folder / self._enter_folder(folder, part)
        return folder / self._claim(folder, relative.name)

    def claim_new_folder(self, parent: PurePosixPath, name: str) -> PurePosixPath:
        return parent / self._claim(parent, name)

    def release(self, path: PurePosixPath) -> None:
        self._taken[path.parent].discard(path.name.casefold())

    def forget_folder(self, folder: PurePosixPath) -> None:
        self.release(folder)
        for registry in (self._taken, self._entry_folders):
            for known in [known for known in registry if known.is_relative_to(folder)]:
                del registry[known]

    def _enter_folder(self, parent: PurePosixPath, name: str) -> str:
        entry_folders = self._entry_folders[parent]
        if name.casefold() not in entry_folders:
            entry_folders[name.casefold()] = self._claim(parent, name)
        return entry_folders[name.casefold()]

    def _claim(self, parent: PurePosixPath, name: str) -> str:
        taken = self._taken[parent]
        candidate = name
        number = 1
        while candidate.casefold() in taken:
            number += 1
            candidate = numbered_component(name, number)
        taken.add(candidate.casefold())
        return candidate
