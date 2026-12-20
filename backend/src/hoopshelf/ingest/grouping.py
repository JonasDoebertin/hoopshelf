import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import PurePosixPath

from hoopshelf.ingest.classify import EMBROIDERY_EXTENSIONS

_DIGIT_RUNS = re.compile(r"(\d+)")
_FOLDER_TOKEN_SEPARATORS = re.compile(r"[\W_]+")


@dataclass(frozen=True)
class EmbroideryFile:
    stored_path: PurePosixPath
    format: str
    original_path: str


@dataclass(frozen=True)
class DesignGroup:
    name: str
    files: tuple[EmbroideryFile, ...]


def _folder_components(parent: PurePosixPath) -> tuple[str, ...]:
    folder_keys = (_single_folder_key(folder) for folder in parent.parts)
    return tuple(key for key in folder_keys if key)


def _single_folder_key(folder: str) -> str:
    return " ".join(token.casefold() for token in _meaningful_tokens(folder))


def _meaningful_tokens(folder: str) -> list[str]:
    """Words of a folder name without the ones that only name an embroidery format."""
    tokens = _FOLDER_TOKEN_SEPARATORS.split(unicodedata.normalize("NFC", folder))
    return [token for token in tokens if token and token.casefold() not in EMBROIDERY_EXTENSIONS]


def stem_key(stored_path: PurePosixPath) -> str:
    return _written_stem(stored_path).casefold()


def _written_stem(path: PurePosixPath) -> str:
    """The file name without extension, or the whole file name if nothing else is left."""
    return (
        unicodedata.normalize("NFC", path.stem).strip()
        or unicodedata.normalize("NFC", path.name).strip()
    )


def natural_sort_key(name: str) -> tuple:
    parts = _DIGIT_RUNS.split(name.casefold())
    return tuple(int(part) if index % 2 else part for index, part in enumerate(parts))


def group_designs(files: Sequence[EmbroideryFile]) -> list[DesignGroup]:
    designs: list[DesignGroup] = []
    for stem_files in _by(files, lambda file: stem_key(PurePosixPath(file.original_path))).values():
        designs.extend(_designs_of_one_stem(stem_files))
    return sorted(
        designs,
        key=lambda design: (
            natural_sort_key(design.name),
            design.name,
            [str(file.stored_path) for file in design.files],
        ),
    )


def _by(files, key) -> dict:
    grouped = defaultdict(list)
    for file in files:
        grouped[key(file)].append(file)
    return grouped


def _designs_of_one_stem(files: list[EmbroideryFile]) -> list[DesignGroup]:
    """Split a stem's files by the folders that tell files of a doubled format apart."""
    stem_name = _most_frequent_stem(files)
    distinguishing = _distinguishing_folder_keys(files)
    if not distinguishing:
        return [_design(stem_name, files)]
    subgroups = _by(
        files,
        lambda file: tuple(
            key for key in _folder_components(file.stored_path.parent) if key in distinguishing
        ),
    )
    labels = _split_labels(subgroups)
    return [
        _design(f"{stem_name} ({label})" if label else stem_name, subgroup_files)
        for label, subgroup_files in zip(labels, subgroups.values(), strict=True)
    ]


def _distinguishing_folder_keys(files: Sequence[EmbroideryFile]) -> set[str]:
    distinguishing: set[str] = set()
    for same_format in _by(files, lambda file: file.format).values():
        if len(same_format) < 2:
            continue
        components = [set(_folder_components(file.stored_path.parent)) for file in same_format]
        distinguishing |= set.union(*components) - set.intersection(*components)
    return distinguishing


def _most_frequent_stem(files: Sequence[EmbroideryFile]) -> str:
    return _most_frequent(_written_stem(PurePosixPath(file.original_path)) for file in files)


def _most_frequent(spellings: Iterable[str]) -> str:
    counts = Counter(spellings)
    return min(counts, key=lambda spelling: (-counts[spelling], spelling))


def _split_labels(subgroups: dict[tuple[str, ...], list[EmbroideryFile]]) -> list[str]:
    folder_names = [
        [_written_folder_name(key, files) for key in split_key]
        for split_key, files in subgroups.items()
    ]
    last_names = [names[-1] if names else "" for names in folder_names]
    if len(set(last_names)) == len(last_names):
        return last_names
    return [" / ".join(names) for names in folder_names]


def _written_folder_name(key: str, files: Sequence[EmbroideryFile]) -> str:
    return _most_frequent(
        _folder_name_without_formats(folder)
        for file in files
        for folder in file.stored_path.parent.parts
        if _single_folder_key(folder) == key
    )


def _folder_name_without_formats(folder: str) -> str:
    written = unicodedata.normalize("NFC", folder).strip()
    tokens = [token for token in _FOLDER_TOKEN_SEPARATORS.split(written) if token]
    if any(token.casefold() in EMBROIDERY_EXTENSIONS for token in tokens):
        return " ".join(_meaningful_tokens(written))
    return written


def _design(name: str, files: Sequence[EmbroideryFile]) -> DesignGroup:
    ordered = sorted(files, key=lambda file: (file.format, str(file.stored_path)))
    return DesignGroup(name=name, files=tuple(ordered))
