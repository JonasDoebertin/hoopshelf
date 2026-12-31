"""Files and photos someone manages by hand: added to a pattern, renamed or hidden.

The original ZIP never changes. A file someone added carries no `zip_sha256`, because no ZIP has
a copy of it. Deleting and moving files is part of `corrections`.
"""

import logging
import os
import re
import secrets
import sqlite3
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from hoopshelf.db.connection import transaction
from hoopshelf.db.patterns import (
    get_file,
    get_image,
    get_pattern,
    insert_file,
    insert_image,
    list_files,
    set_file_name,
    set_image_hidden,
)
from hoopshelf.disk import write_folder_to_disk
from hoopshelf.ingest.classify import FileKind, classify_file, is_pdf
from hoopshelf.ingest.companions import companions_by_exp
from hoopshelf.ingest.corrections import (
    DERIVATIVE_SIZES,
    CorrectionRejected,
    FileNotFound,
    discard_derivatives,
    ensure_pattern_idle,
    finish_correction,
    keep_a_cover,
    move_derivatives_into_place,
)
from hoopshelf.ingest.document_pages import draw_page_preview
from hoopshelf.ingest.documents import DocumentText, read_document
from hoopshelf.ingest.zipnames import (
    numbered_component,
    replace_path_separators,
    sanitize_component,
)
from hoopshelf.paths import Paths
from hoopshelf.previews.images import write_derivatives

FALLBACK_FILE_NAME = "file"
_FORBIDDEN_IN_NAMES = re.compile(r'[\\/:*?"<>|\x00-\x1f\x7f]')

logger = logging.getLogger(__name__)


class ImageNotFound(CorrectionRejected):
    code = "image_not_found"


class PhotoFormatUnsupported(CorrectionRejected):
    code = "photo_format_unsupported"


class PhotoUnreadable(CorrectionRejected):
    code = "photo_unreadable"


class FileNeedsUpload(CorrectionRejected):
    """Embroidery files and ZIPs become patterns of their own."""

    code = "file_needs_upload"


class FileNotRenamable(CorrectionRejected):
    """An embroidery file downloads under the name of its design, not under its own."""

    code = "file_not_renamable"


class FileNameMissing(CorrectionRejected):
    code = "file_name_missing"


class FileNameInvalid(CorrectionRejected):
    code = "file_name_invalid"


class FileNameTaken(CorrectionRejected):
    code = "file_name_taken"


class ImageNotHideable(CorrectionRejected):
    """Only photos can be hidden; a stitch preview belongs to its design."""

    code = "image_not_hideable"


@dataclass(frozen=True)
class ReceivedFile:
    """A file on the disk of the library that waits for its place in a pattern."""

    part: Path
    name: str
    size_bytes: int
    sha256: str


def addable_name(name: str, *, only_photos: bool) -> str:
    """The name to store the file under, if files of its type can be added to a pattern."""
    composed = replace_path_separators(unicodedata.normalize("NFC", name)).lstrip(". ")
    safe_name = sanitize_component(composed) if composed else FALLBACK_FILE_NAME
    kind = _kind_of(safe_name)
    if only_photos and kind != "image":
        raise PhotoFormatUnsupported(name)
    if kind == "embroidery" or PurePosixPath(safe_name).suffix.lower() == ".zip":
        raise FileNeedsUpload(name)
    return safe_name


def add_file(
    conn: sqlite3.Connection, paths: Paths, pattern_id: int, received: ReceivedFile
) -> int:
    """Move a received file into the pattern; a taken name gets a number.

    A picture becomes a photo of the pattern. Documents are read for the search like those of a
    ZIP, and the first page of a PDF is drawn after the file is stored.
    """
    ensure_pattern_idle(conn, paths, pattern_id)
    kind = _kind_of(received.name)
    document = read_document(received.part, received.name) if kind == "instruction" else None
    derivatives = _draw_photo(paths, pattern_id, received.part) if kind == "image" else {}
    try:
        file_id = _store(conn, paths, pattern_id, received, kind, document, derivatives)
    finally:
        discard_derivatives(derivatives)
    if kind == "instruction" and is_pdf(received.name):
        _draw_first_page(conn, paths, file_id)
    return pattern_id


def rename_file(conn: sqlite3.Connection, paths: Paths, file_id: int, stem: str) -> int:
    """Rename a file here and in the library folder; its extension stays."""
    restore_name = None
    try:
        with transaction(conn):
            file = get_file(conn, file_id)
            if file is None:
                raise FileNotFound(file_id)
            pattern_id = file["pattern_id"]
            ensure_pattern_idle(conn, paths, pattern_id)
            files = list_files(conn, pattern_id)
            if file_id not in renamable_file_ids(files):
                raise FileNotRenamable(file_id)
            name = _name_with_stem(file["name"], stem)
            if name == file["name"]:
                return pattern_id
            if _comparable(name) in _names_of(other for other in files if other["id"] != file_id):
                raise FileNameTaken(name)
            folder_name = get_pattern(conn, pattern_id)["folder_name"]
            source = _stored_file(paths, folder_name, file["stored_path"])
            target = source.with_name(name)
            if os.path.lexists(target) and not os.path.samefile(source, target):
                raise FileNameTaken(name)
            os.rename(source, target)
            restore_name = target, source
            stored_path = PurePosixPath(file["stored_path"]).with_name(name).as_posix()
            set_file_name(conn, file_id, name=name, stored_path=stored_path)
            finish_correction(conn, pattern_id)
    except BaseException:
        if restore_name is not None:
            os.rename(*restore_name)
        raise
    return pattern_id


def renamable_file_ids(files: Iterable[sqlite3.Row]) -> set[int]:
    """Instructions, and files without a design unless a machine reads them as a pair.

    The embroidery and other files of a design download under the name of the design.
    """
    files = list(files)
    companions = companions_by_exp(files)
    paired = companions.keys() | {file["id"] for pair in companions.values() for file in pair}
    return {
        file["id"]
        for file in files
        if file["kind"] == "instruction"
        or (file["kind"] != "image" and file["design_id"] is None and file["id"] not in paired)
    }


def set_photo_hidden(conn: sqlite3.Connection, paths: Paths, image_id: int, hidden: bool) -> int:
    """Hide a photo or show it again; a hidden cover makes room for the next picture."""
    with transaction(conn):
        image = get_image(conn, image_id)
        if image is None:
            raise ImageNotFound(image_id)
        pattern_id = image["pattern_id"]
        ensure_pattern_idle(conn, paths, pattern_id)
        if image["kind"] != "photo":
            raise ImageNotHideable(image_id)
        set_image_hidden(conn, image_id, hidden)
        keep_a_cover(conn, pattern_id)
        return finish_correction(conn, pattern_id)


def _kind_of(name: str) -> FileKind:
    kind, _ = classify_file(name)
    return kind


def _store(
    conn: sqlite3.Connection,
    paths: Paths,
    pattern_id: int,
    received: ReceivedFile,
    kind: FileKind,
    document: DocumentText | None,
    derivatives: dict[str, Path],
) -> int:
    placed = None
    try:
        with transaction(conn):
            ensure_pattern_idle(conn, paths, pattern_id)
            files_dir = paths.pattern_files_dir(get_pattern(conn, pattern_id)["folder_name"])
            files_dir.mkdir(exist_ok=True)
            taken = _names_of(list_files(conn, pattern_id)) | {
                _comparable(entry.name) for entry in files_dir.iterdir()
            }
            name = _free_name(received.name, taken)
            os.rename(received.part, files_dir / name)
            placed = files_dir / name
            write_folder_to_disk(files_dir)
            file_id = insert_file(
                conn,
                pattern_id=pattern_id,
                kind=kind,
                name=name,
                original_path=name,
                stored_path=name,
                size_bytes=received.size_bytes,
                sha256=received.sha256,
                extracted_text=document and document.text,
                heading=document and document.heading,
                page_count=document and document.page_count,
            )
            if kind == "image":
                image_id = insert_image(conn, pattern_id=pattern_id, kind="photo", file_id=file_id)
                move_derivatives_into_place(derivatives, paths, pattern_id, image_id)
                keep_a_cover(conn, pattern_id)
            finish_correction(conn, pattern_id)
    except BaseException:
        if placed is not None:
            placed.unlink(missing_ok=True)
        raise
    return file_id


def _draw_photo(paths: Paths, pattern_id: int, photo: Path) -> dict[str, Path]:
    """Draw into temporary files next to the final derivatives, so a rename moves them there."""
    token = secrets.token_hex(8)
    temporaries = {
        size: paths.pattern_previews_dir(pattern_id) / f".photo-{token}-{size}.webp"
        for size in DERIVATIVE_SIZES
    }
    if not write_derivatives(photo, temporaries["thumb"], temporaries["full"]):
        raise PhotoUnreadable(photo)
    return temporaries


def _draw_first_page(conn: sqlite3.Connection, paths: Paths, file_id: int) -> None:
    try:
        draw_page_preview(conn, paths, file_id)
    except Exception:
        logger.warning("PDF %d has no page preview until the next start", file_id, exc_info=True)


def _free_name(name: str, taken: set[str]) -> str:
    candidate, number = name, 1
    while _comparable(candidate) in taken:
        number += 1
        candidate = numbered_component(name, number)
    return candidate


def _names_of(files: Iterable[sqlite3.Row]) -> set[str]:
    return {_comparable(file["name"]) for file in files}


def _comparable(name: str) -> str:
    """Equal for names that some file system takes for the same."""
    return unicodedata.normalize("NFC", name).casefold()


def _name_with_stem(name: str, stem: str) -> str:
    extension = PurePosixPath(name).suffix
    stem = unicodedata.normalize("NFC", stem).strip()
    if extension and stem.lower().endswith(extension.lower()):
        stem = stem[: -len(extension)].rstrip()
    if not stem:
        raise FileNameMissing(name)
    if _FORBIDDEN_IN_NAMES.search(stem):
        raise FileNameInvalid(stem)
    stem = stem.strip(". ")
    if not stem:
        raise FileNameMissing(name)
    return sanitize_component(f"{stem}{extension}")


def _stored_file(paths: Paths, folder_name: str, stored_path: str) -> Path:
    files_dir = paths.pattern_files_dir(folder_name).resolve()
    path = files_dir / stored_path
    if not path.resolve().is_relative_to(files_dir) or not path.is_file():
        raise FileNotFound(stored_path)
    return path
