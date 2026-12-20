import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import PurePosixPath

from hoopshelf.ingest.classify import EMBROIDERY_EXTENSIONS

_DIGIT_RUNS = re.compile(r"(\d+)")


@dataclass(frozen=True)
class EmbroideryFile:
    stored_path: PurePosixPath
    format: str
    original_path: str


@dataclass(frozen=True)
class DesignGroup:
    name: str
    files: tuple[EmbroideryFile, ...]


def folder_key(parent: PurePosixPath) -> str:
    folder_keys = (_single_folder_key(folder) for folder in parent.parts)
    return "/".join(key for key in folder_keys if key)


def _single_folder_key(folder: str) -> str:
    tokens = re.split(r"[\W_]+", unicodedata.normalize("NFC", folder).casefold())
    return " ".join(token for token in tokens if token and token not in EMBROIDERY_EXTENSIONS)


def stem_key(stored_path: PurePosixPath) -> str:
    return _written_stem(stored_path).casefold()


def _written_stem(path: PurePosixPath) -> str:
    return unicodedata.normalize("NFC", path.stem).strip()


def natural_sort_key(name: str) -> tuple:
    parts = _DIGIT_RUNS.split(name.casefold())
    return tuple(int(part) if index % 2 else part for index, part in enumerate(parts))


def group_designs(files: Sequence[EmbroideryFile]) -> list[DesignGroup]:
    designs: list[DesignGroup] = []
    for stem_files in _by(files, lambda file: stem_key(PurePosixPath(file.original_path))).values():
        designs.extend(_designs_of_one_stem(stem_files))
    return sorted(designs, key=lambda design: (natural_sort_key(design.name), design.name))


def _by(files, key) -> dict:
    grouped = defaultdict(list)
    for file in files:
        grouped[key(file)].append(file)
    return grouped


def _designs_of_one_stem(files: list[EmbroideryFile]) -> list[DesignGroup]:
    stem_name = _most_frequent_stem(files)
    if not _holds_a_format_twice(files):
        return [_design(stem_name, files)]
    subgroups = _by(files, lambda file: folder_key(file.stored_path.parent))
    if len(subgroups) == 1:
        return [_design(stem_name, files)]
    labels = _distinguishing_labels(list(subgroups.values()))
    return [
        _design(f"{stem_name} ({label})" if label else stem_name, subgroup_files)
        for label, subgroup_files in zip(labels, subgroups.values(), strict=True)
    ]


def _holds_a_format_twice(files: Sequence[EmbroideryFile]) -> bool:
    return len({file.format for file in files}) < len(files)


def _most_frequent_stem(files: Sequence[EmbroideryFile]) -> str:
    spellings = Counter(_written_stem(PurePosixPath(file.original_path)) for file in files)
    return min(spellings, key=lambda spelling: (-spellings[spelling], spelling))


def _distinguishing_labels(subgroups: list[list[EmbroideryFile]]) -> list[str]:
    folders_per_subgroup = [_meaningful_folders(group[0].stored_path.parent) for group in subgroups]
    last_folders = [folders[-1] if folders else "" for folders in folders_per_subgroup]
    if len(set(last_folders)) == len(last_folders):
        return last_folders
    return [" / ".join(folders) for folders in folders_per_subgroup]


def _meaningful_folders(parent: PurePosixPath) -> list[str]:
    return [folder for folder in parent.parts if _single_folder_key(folder)]


def _design(name: str, files: Sequence[EmbroideryFile]) -> DesignGroup:
    ordered = sorted(files, key=lambda file: (file.format, str(file.stored_path)))
    return DesignGroup(name=name, files=tuple(ordered))
