import re
import unicodedata
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Literal

from hoopshelf.ingest.classify import EMBROIDERY_EXTENSIONS
from hoopshelf.naturalsort import natural_sort_key
from hoopshelf.search.folding import fold_text

_ZIP_EXTENSION = re.compile(r"\.zip$", re.IGNORECASE)
_BROWSER_COPY_COUNTER = re.compile(r"\s*\(\d{1,2}\)$")
_WORD_SEPARATORS = re.compile(r"[_\-+.\s]+")
_UNDERSCORES_AND_SPACES = re.compile(r"[_\s]+")
_EDGE_DOTS_AND_SPACES = re.compile(r"^[\s.]+|[\s.]+$")
_FALLBACK_TITLE = "Pattern"
_NOT_LETTERS = re.compile(r"[\W\d_]+")
_WRITTEN_OUT_UMLAUTS = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue"})
_MIN_WORD_LENGTH = 3
_MIN_WORD_START_LENGTH = 4
_WORDS_THAT_NAME_NO_PATTERN = EMBROIDERY_EXTENSIONS | {
    *("zip", "pdf", "set", "neu", "new", "final", "version"),
    *("und", "mit", "fuer", "der", "die", "das", "and", "with", "for", "the"),
    *("datei", "dateien", "stickdatei", "stickdateien", "stickmuster", "muster", "motiv"),
    *("motive", "anleitung", "anleitungen", "bestellung", "formate", "alle"),
    *("file", "files", "design", "designs", "pattern", "patterns", "embroidery", "machine"),
    *("instruction", "instructions", "download", "downloads", "order", "formats", "all"),
}


@dataclass(frozen=True)
class TitleSuggestion:
    title: str
    source: Literal["pdf_heading", "folder_name", "zip_name", "design_name"]
    detail: str


def clean_zip_name(zip_name: str) -> str:
    return _clean_name(_ZIP_EXTENSION.sub("", zip_name))


def clean_design_name(design_name: str) -> str:
    """The name as a title; one with spaces was written for people, so its signs stay."""
    separators = _UNDERSCORES_AND_SPACES if " " in design_name.strip() else _WORD_SEPARATORS
    return _as_title(separators.sub(" ", design_name).strip(), design_name)


def _clean_name(raw_name: str) -> str:
    without_counter = _BROWSER_COPY_COUNTER.sub("", raw_name)
    return _as_title(_WORD_SEPARATORS.sub(" ", without_counter).strip(), raw_name)


def _as_title(words: str, raw_name: str) -> str:
    if not words:
        return _EDGE_DOTS_AND_SPACES.sub("", raw_name) or _FALLBACK_TITLE
    if words == words.lower():
        return " ".join(_capitalized(word) for word in words.split(" "))
    return words


def _capitalized(word: str) -> str:
    first = word[0].upper()
    return (first if len(first) == 1 else word[0]) + word[1:]


def pdfs_in_title_order(paths: Iterable[PurePosixPath]) -> list[PurePosixPath]:
    """PDFs in the order their headings are tried as title: folder depth, then name."""
    return sorted(
        (path for path in paths if path.suffix.lower() == ".pdf"),
        key=lambda path: (len(path.parent.parts), natural_sort_key(path.name), path.as_posix()),
    )


def folder_of_all(paths: Sequence[PurePosixPath]) -> str | None:
    """The top-level folder that holds all these files, if there is one."""
    top_level_folders = {path.parts[0] if len(path.parts) > 1 else None for path in paths}
    return top_level_folders.pop() if len(top_level_folders) == 1 else None


def suggest_title(
    zip_name: str,
    pdf_headings: Iterable[str | None],
    *,
    folder_name: str | None = None,
    design_names: Sequence[str] = (),
) -> TitleSuggestion:
    """The first PDF heading that is about this pattern, else the folder, else the ZIP name.

    Many PDFs open with the name of the shop or of the worksheet, so a heading has to share a
    word with the names in the ZIP. One design of several does not name the whole pattern.
    """
    names = [_ZIP_EXTENSION.sub("", zip_name), folder_name or ""]
    if len(design_names) == 1:
        names.extend(design_names)
    known_words = set().union(*map(_naming_words, names))
    for heading in pdf_headings:
        if heading and (not known_words or _share_a_word(_naming_words(heading), known_words)):
            return TitleSuggestion(title=heading, source="pdf_heading", detail=heading)
    if folder_name and _naming_words(folder_name):
        return TitleSuggestion(
            title=_clean_name(folder_name), source="folder_name", detail=folder_name
        )
    return TitleSuggestion(title=clean_zip_name(zip_name), source="zip_name", detail=zip_name)


def _naming_words(name: str) -> set[str]:
    """The words that can tell what a pattern is, written alike with and without umlauts."""
    written_out = unicodedata.normalize("NFC", name).lower().translate(_WRITTEN_OUT_UMLAUTS)
    words = _NOT_LETTERS.split(fold_text(written_out))
    return {
        word
        for word in words
        if len(word) >= _MIN_WORD_LENGTH and word not in _WORDS_THAT_NAME_NO_PATTERN
    }


def _share_a_word(words: set[str], other_words: set[str]) -> bool:
    return any(_same_word(word, other) for word in words for other in other_words)


def _same_word(word: str, other: str) -> bool:
    """Compounds and plurals count: "Herbst" is in "Herbstblätter", "leaf" is not in "leaves"."""
    shorter, longer = sorted((word, other), key=len)
    return word == other or (len(shorter) >= _MIN_WORD_START_LENGTH and longer.startswith(shorter))
