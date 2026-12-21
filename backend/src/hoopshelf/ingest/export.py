import re
import shutil
import unicodedata
import zipfile
from collections.abc import Iterable, Sequence
from pathlib import Path, PurePosixPath

from hoopshelf.paths import Paths

FALLBACK_ARCHIVE_TITLE = "Pattern"
_NON_ALPHANUMERIC_RUNS = re.compile(r"[\W_]+")


def download_file_name(title: str, fmt: str) -> str:
    composed = unicodedata.normalize("NFC", title)
    words = [word for word in _NON_ALPHANUMERIC_RUNS.split(composed) if word]
    return f"{'-'.join(words) or FALLBACK_ARCHIVE_TITLE}_{fmt}.zip"


def unique_archive_names(names: Iterable[str]) -> list[str]:
    """Number repeated names, ignoring case because the archive is unpacked on any file system."""
    taken: set[str] = set()
    unique = []
    for name in names:
        candidate = name
        counter = 2
        while candidate.casefold() in taken:
            candidate = _with_counter(name, counter)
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


def _with_counter(name: str, counter: int) -> str:
    path = PurePosixPath(name)
    return f"{path.stem} ({counter}){path.suffix}"
