"""Corrections to how the files of a pattern are grouped into designs.

Who owns which transaction:

- `rename_design` and `set_design_comment` only change rows. They run inside the caller's
  transaction, after the caller has checked `ensure_pattern_idle`.
- `move_file` and `delete_file` own a short transaction that checks the rules and regroups the
  rows. A design left without files is deleted, and a design whose preview source left it
  loses its source and measurements, so no row ever points at a file the design no longer has.
  After the commit they remove deleted files from disk and refresh the affected designs.
- `refresh_design` never draws inside a transaction: SQLite has one write lock and drawing a
  large design takes seconds. It reads a snapshot of the design, reads and draws outside any
  transaction into temporary files, then applies the result in a second short transaction
  that first checks the snapshot still holds. Old files are removed after that commit.

The first transaction marks every design it leaves to be refreshed, and the transaction that
stores the new preview clears the mark. A crash between the two leaves a marked design
without measurements and with its last preview, never a row that points at a missing file.
After the next start, `repair_interrupted_corrections` refreshes marked designs in the
background, off the request path.
"""

import logging
import os
import secrets
import sqlite3
import threading
import time
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from pyembroidery import EmbPattern

from hoopshelf.db.connection import connect, transaction
from hoopshelf.db.patterns import (
    DESIGN_COMMENT_MAX_LENGTH,
    DESIGN_NAME_MAX_LENGTH,
    bump_image_version,
    can_be_cover,
    choose_default_cover,
    delete_design,
    delete_file_row,
    delete_image,
    get_design,
    get_file,
    get_pattern,
    get_stitch_image,
    insert_image,
    list_design_files,
    list_designs,
    list_designs_pending_refresh,
    list_images,
    set_cover,
    set_file_design,
    set_refresh_pending,
    touch_pattern,
    update_design,
)
from hoopshelf.db.taxonomy import normalize_name
from hoopshelf.ingest.companions import companions_of, format_of_other_file
from hoopshelf.ingest.grouping import DesignGroup, EmbroideryFile
from hoopshelf.ingest.library import pattern_folder_state
from hoopshelf.ingest.reading import measurement_columns, read_design
from hoopshelf.paths import Paths
from hoopshelf.previews.embroidery import (
    STITCH_DRAWING_VERSION,
    DesignInfo,
    draw_stitch_preview,
)
from hoopshelf.previews.images import write_derivatives
from hoopshelf.search.index import reindex_pattern
from hoopshelf.settings.store import Settings, load_settings

MOVABLE_KINDS = frozenset({"embroidery", "instruction", "other"})
REFRESH_ATTEMPTS = 2
REPAIR_MAX_DESIGNS = 20
REPAIR_MAX_SECONDS = 60.0
DERIVATIVE_SIZES = ("thumb", "full")

logger = logging.getLogger(__name__)


class CorrectionRejected(Exception):
    """A correction the rules do not allow; `code` names the rule."""

    code: str


class PatternNotFound(CorrectionRejected):
    """The pattern was deleted, for example from another tab, while it was corrected."""

    code = "pattern_not_found"


class FileNotFound(CorrectionRejected):
    code = "file_not_found"


class DesignNotFound(CorrectionRejected):
    code = "design_not_found"


class PatternBusy(CorrectionRejected):
    """The worker still reads the files of the pattern or draws its previews."""

    code = "pattern_busy"


class PatternFolderMissing(CorrectionRejected):
    """The folder of a finished pattern is gone from the library; waiting does not bring it back."""

    code = "pattern_folder_missing"


class FileNotMovable(CorrectionRejected):
    code = "file_not_movable"


class DesignNotInPattern(CorrectionRejected):
    code = "design_not_in_pattern"


class DesignNameTaken(CorrectionRejected):
    code = "design_name_taken"


def ensure_pattern_idle(conn: sqlite3.Connection, paths: Paths, pattern_id: int) -> None:
    """Reject corrections while a job works on the pattern or its files are not in place."""
    pattern = get_pattern(conn, pattern_id)
    if pattern is None:
        raise PatternNotFound(pattern_id)
    state = pattern_folder_state(conn, paths, pattern_id, pattern["folder_name"])
    if state == "busy":
        raise PatternBusy(pattern_id)
    if state == "missing":
        raise PatternFolderMissing(pattern_id)


def pattern_of_design(conn: sqlite3.Connection, design_id: int) -> int:
    design = get_design(conn, design_id)
    if design is None:
        raise DesignNotFound(design_id)
    return design["pattern_id"]


def rename_design(conn: sqlite3.Connection, design_id: int, name: str) -> int:
    """Runs inside the caller's transaction, after `ensure_pattern_idle`."""
    pattern_id = pattern_of_design(conn, design_id)
    name = normalize_name(name)
    if not 1 <= len(name) <= DESIGN_NAME_MAX_LENGTH:
        raise ValueError(f"Design names have 1 to {DESIGN_NAME_MAX_LENGTH} characters")
    if any(
        other["id"] != design_id and other["name"].casefold() == name.casefold()
        for other in list_designs(conn, pattern_id)
    ):
        raise DesignNameTaken(name)
    update_design(conn, design_id, {"name": name})
    return finish_correction(conn, pattern_id)


def set_design_comment(conn: sqlite3.Connection, design_id: int, comment: str) -> int:
    """Runs inside the caller's transaction, after `ensure_pattern_idle`."""
    pattern_id = pattern_of_design(conn, design_id)
    if len(comment) > DESIGN_COMMENT_MAX_LENGTH:
        raise ValueError(f"Comments have up to {DESIGN_COMMENT_MAX_LENGTH} characters")
    update_design(conn, design_id, {"comment": comment})
    return finish_correction(conn, pattern_id)


def move_file(
    conn: sqlite3.Connection,
    paths: Paths,
    settings: Settings,
    file_id: int,
    design_id: int | None,
) -> int:
    """Move a file to another design of its pattern, or to "Other files" with None.

    An EXP takes its companions along. The last other file of a design takes the instructions
    of the design along.
    """
    with transaction(conn):
        file = _existing_file(conn, file_id)
        pattern_id = file["pattern_id"]
        ensure_pattern_idle(conn, paths, pattern_id)
        if file["kind"] not in MOVABLE_KINDS:
            raise FileNotMovable(file_id)
        if design_id is not None and not _is_design_of(conn, design_id, pattern_id):
            raise DesignNotInPattern(design_id)
        if design_id == file["design_id"]:
            return pattern_id
        images_before = image_ids_of(conn, pattern_id)
        for moved in (file, *companions_of(conn, file)):
            set_file_design(conn, moved["id"], design_id, _format_in_design(moved, design_id))
        _move_lone_instructions(conn, file["design_id"], design_id)
        remaining = _settle_designs(conn, _designs_redrawn_after(file, design_id))
        keep_a_cover(conn, pattern_id)
        finish_correction(conn, pattern_id)
        removed_images = images_before - image_ids_of(conn, pattern_id)
    remove_derivatives(paths, pattern_id, removed_images)
    for remaining_design_id in remaining:
        refresh_design(conn, paths, settings, remaining_design_id)
    return pattern_id


def delete_file(conn: sqlite3.Connection, paths: Paths, settings: Settings, file_id: int) -> int:
    """Delete a file of any kind, and the companions of an EXP, from its pattern and `files/`."""
    with transaction(conn):
        file = _existing_file(conn, file_id)
        pattern_id = file["pattern_id"]
        ensure_pattern_idle(conn, paths, pattern_id)
        folder_name = get_pattern(conn, pattern_id)["folder_name"]
        images_before = image_ids_of(conn, pattern_id)
        deleted_files = (file, *companions_of(conn, file))
        for deleted in deleted_files:
            delete_file_row(conn, deleted["id"])
        _move_lone_instructions(conn, file["design_id"], None)
        remaining = _settle_designs(conn, _designs_redrawn_after(file))
        keep_a_cover(conn, pattern_id)
        finish_correction(conn, pattern_id)
        removed_images = images_before - image_ids_of(conn, pattern_id)
    for deleted in deleted_files:
        remove_stored_file(paths, folder_name, deleted["stored_path"])
    remove_derivatives(paths, pattern_id, removed_images)
    _remove_page_preview(paths, pattern_id, file_id)
    for remaining_design_id in remaining:
        refresh_design(conn, paths, settings, remaining_design_id)
    return pattern_id


def refresh_design(
    conn: sqlite3.Connection, paths: Paths, settings: Settings, design_id: int
) -> None:
    """Choose the preview source again, measure it and redraw the preview.

    Must run outside any transaction. When the design changes while it is drawn, the drawing
    is discarded and done once more; when it changes again, the design keeps what it has and
    the correction that changed it refreshes it.
    """
    for _ in range(REFRESH_ATTEMPTS):
        snapshot = _take_snapshot(conn, design_id)
        if snapshot is None:
            return
        drawing = _draw(paths, settings, snapshot)
        try:
            removed_images = _apply(conn, paths, snapshot, drawing)
        finally:
            drawing.discard()
        if removed_images is not None:
            remove_derivatives(paths, snapshot.pattern_id, removed_images)
            return
    logger.info("Design %d changed while its preview was drawn; it keeps its preview", design_id)


def remove_preview_temporaries(paths: Paths) -> None:
    """Remove the temporary previews a stopped process left behind; runs before serving."""
    for temporary in paths.previews_dir.glob("*/.*"):
        try:
            if temporary.is_file():
                temporary.unlink()
        except OSError:
            logger.warning("Temporary preview %s stays until the next start", temporary)


def repair_interrupted_corrections(
    conn: sqlite3.Connection, paths: Paths, settings: Settings
) -> None:
    """Refresh the designs a stopped process left marked between the two transactions.

    Its files are untrusted, so one run repairs a bounded number of designs, and each mark
    is cleared before the files are parsed: a file that fails or stops the process is never
    parsed again. A design whose pattern a job still holds keeps its mark for the next start.
    """
    deadline = time.monotonic() + REPAIR_MAX_SECONDS
    for design_id in list_designs_pending_refresh(conn, REPAIR_MAX_DESIGNS):
        if time.monotonic() >= deadline:
            return
        with transaction(conn):
            design = get_design(conn, design_id)
            pattern = design and get_pattern(conn, design["pattern_id"])
            if pattern is None or not _is_idle(conn, paths, pattern):
                continue
            set_refresh_pending(conn, design_id, False)
        try:
            refresh_design(conn, paths, settings, design_id)
        except Exception:
            logger.warning("Design %d keeps its old preview", design_id, exc_info=True)


def start_repair_in_background(paths: Paths) -> threading.Thread:
    thread = threading.Thread(
        target=_repair_in_background, args=(paths,), name="hoopshelf-repair", daemon=True
    )
    thread.start()
    return thread


def _repair_in_background(paths: Paths) -> None:
    try:
        conn = connect(paths.db_file)
        try:
            repair_interrupted_corrections(conn, paths, load_settings(conn))
        finally:
            conn.close()
    except Exception:
        logger.exception("Repairing interrupted corrections failed")


@dataclass(frozen=True)
class _Snapshot:
    """What a design reads its preview from; the drawing is valid while this still holds."""

    design_id: int
    pattern_id: int
    folder_name: str
    name: str
    files: tuple[sqlite3.Row, ...]

    def still_holds(self, conn: sqlite3.Connection) -> bool:
        current = _take_snapshot(conn, self.design_id)
        return current is not None and current.key == self.key

    @property
    def key(self) -> tuple:
        return (
            self.pattern_id,
            self.folder_name,
            tuple((file["id"], file["stored_path"], file["format"]) for file in self.files),
        )


@dataclass(frozen=True)
class _Drawing:
    """The reading of a snapshot and its preview, drawn into temporary derivatives."""

    source_file_id: int | None
    info: DesignInfo | None
    derivatives: dict[str, Path] | None

    def move_into_place(self, paths: Paths, pattern_id: int, image_id: int) -> None:
        move_derivatives_into_place(self.derivatives, paths, pattern_id, image_id)

    def discard(self) -> None:
        discard_derivatives(self.derivatives or {})


def _take_snapshot(conn: sqlite3.Connection, design_id: int) -> _Snapshot | None:
    design = get_design(conn, design_id)
    pattern = design and get_pattern(conn, design["pattern_id"])
    if pattern is None:
        return None
    return _Snapshot(
        design_id=design_id,
        pattern_id=design["pattern_id"],
        folder_name=pattern["folder_name"],
        name=design["name"],
        files=tuple(
            file
            for file in list_design_files(conn, design_id)
            if file["kind"] == "embroidery" and file["format"]
        ),
    )


def _draw(paths: Paths, settings: Settings, snapshot: _Snapshot) -> _Drawing:
    reading = read_design(
        DesignGroup(
            name=snapshot.name,
            files=tuple(
                EmbroideryFile(
                    PurePosixPath(file["stored_path"]), file["format"], file["original_path"]
                )
                for file in snapshot.files
            ),
        ),
        paths.pattern_files_dir(snapshot.folder_name),
        settings.preferred_format,
    )
    if reading.source is None:
        return _Drawing(source_file_id=None, info=None, derivatives=None)
    source_file_id = next(
        file["id"]
        for file in snapshot.files
        if PurePosixPath(file["stored_path"]) == reading.source.stored_path
    )
    derivatives = draw_derivatives(paths, snapshot.pattern_id, snapshot.design_id, reading.pattern)
    return _Drawing(source_file_id=source_file_id, info=reading.info, derivatives=derivatives)


def draw_derivatives(
    paths: Paths, pattern_id: int, design_id: int, embroidery: EmbPattern
) -> dict[str, Path] | None:
    """Draw into temporary files next to the final derivatives, so a rename moves them there."""
    token = secrets.token_hex(8)
    temporaries = {
        size: paths.pattern_previews_dir(pattern_id) / f".design-{design_id}-{token}-{size}.webp"
        for size in DERIVATIVE_SIZES
    }
    try:
        drawing = draw_stitch_preview(embroidery)
        if write_derivatives(drawing, temporaries["thumb"], temporaries["full"]):
            return temporaries
    except Exception:
        logger.warning("Preview of design %d could not be drawn", design_id, exc_info=True)
    discard_derivatives(temporaries)
    return None


def move_derivatives_into_place(
    derivatives: dict[str, Path], paths: Paths, pattern_id: int, image_id: int
) -> None:
    for size, temporary in derivatives.items():
        os.replace(temporary, paths.image_derivative(pattern_id, image_id, size))


def discard_derivatives(derivatives: dict[str, Path]) -> None:
    for temporary in derivatives.values():
        temporary.unlink(missing_ok=True)


def _apply(
    conn: sqlite3.Connection, paths: Paths, snapshot: _Snapshot, drawing: _Drawing
) -> set[int] | None:
    """Store the drawing; returns the ids of removed images, or None if the snapshot is stale."""
    with transaction(conn):
        pattern = get_pattern(conn, snapshot.pattern_id)
        if pattern is None or not _is_idle(conn, paths, pattern) or not snapshot.still_holds(conn):
            return None
        update_design(
            conn,
            snapshot.design_id,
            {
                **measurement_columns(drawing.info),
                "preview_source_file_id": drawing.source_file_id,
            },
        )
        image = get_stitch_image(conn, snapshot.design_id)
        removed_images = set()
        if drawing.derivatives is not None:
            if image is None:
                image_id = insert_image(
                    conn,
                    pattern_id=snapshot.pattern_id,
                    kind="stitch",
                    design_id=snapshot.design_id,
                    drawing_version=STITCH_DRAWING_VERSION,
                )
            else:
                image_id = image["id"]
                bump_image_version(conn, image_id, drawing_version=STITCH_DRAWING_VERSION)
            drawing.move_into_place(paths, snapshot.pattern_id, image_id)
        elif image is not None:
            delete_image(conn, image["id"])
            removed_images.add(image["id"])
        set_refresh_pending(conn, snapshot.design_id, False)
        keep_a_cover(conn, snapshot.pattern_id)
        finish_correction(conn, snapshot.pattern_id)
    return removed_images


def _designs_redrawn_after(file: sqlite3.Row, *other_design_ids: int | None) -> tuple:
    """The designs a moved or deleted file may change; an instruction changes no preview."""
    return () if file["kind"] == "instruction" else (file["design_id"], *other_design_ids)


def _move_lone_instructions(
    conn: sqlite3.Connection, design_id: int | None, new_design_id: int | None
) -> None:
    """Instructions alone make no design, so they leave one that lost its other files."""
    if design_id is None:
        return
    files = list_design_files(conn, design_id)
    if all(file["kind"] == "instruction" for file in files):
        for file in files:
            set_file_design(conn, file["id"], new_design_id, file["format"])


def _settle_designs(conn: sqlite3.Connection, design_ids: tuple[int | None, ...]) -> list[int]:
    """Delete designs left without files and drop sources that left their design.

    Returns the designs that remain and need a refresh.
    """
    remaining = []
    for design_id in design_ids:
        if design_id is None:
            continue
        file_ids = {file["id"] for file in list_design_files(conn, design_id)}
        if not file_ids:
            delete_design(conn, design_id)
            continue
        if get_design(conn, design_id)["preview_source_file_id"] not in file_ids:
            update_design(
                conn,
                design_id,
                {**measurement_columns(None), "preview_source_file_id": None},
            )
        set_refresh_pending(conn, design_id, True)
        remaining.append(design_id)
    return remaining


def _is_idle(conn: sqlite3.Connection, paths: Paths, pattern: sqlite3.Row) -> bool:
    return pattern_folder_state(conn, paths, pattern["id"], pattern["folder_name"]) == "in_place"


def _is_design_of(conn: sqlite3.Connection, design_id: int, pattern_id: int) -> bool:
    design = get_design(conn, design_id)
    return design is not None and design["pattern_id"] == pattern_id


def _existing_file(conn: sqlite3.Connection, file_id: int) -> sqlite3.Row:
    file = get_file(conn, file_id)
    if file is None:
        raise FileNotFound(file_id)
    return file


def _format_in_design(file: sqlite3.Row, design_id: int | None) -> str | None:
    """Other files carry their extension as format only while they belong to a design."""
    if file["kind"] != "other":
        return file["format"]
    if design_id is None:
        return None
    return format_of_other_file(file["name"])


def keep_a_cover(conn: sqlite3.Connection, pattern_id: int) -> None:
    """Pick the default cover when the current one is gone or hidden, or there was none yet."""
    cover_image_id = get_pattern(conn, pattern_id)["cover_image_id"]
    if cover_image_id is None or not can_be_cover(conn, cover_image_id, pattern_id):
        set_cover(conn, pattern_id, choose_default_cover(conn, pattern_id))


def finish_correction(conn: sqlite3.Connection, pattern_id: int) -> int:
    reindex_pattern(conn, pattern_id)
    touch_pattern(conn, pattern_id)
    return pattern_id


def image_ids_of(conn: sqlite3.Connection, pattern_id: int) -> set[int]:
    return {image["id"] for image in list_images(conn, pattern_id)}


def remove_stored_file(paths: Paths, folder_name: str, stored_path: str) -> None:
    files_dir = paths.pattern_files_dir(folder_name).resolve()
    path = (files_dir / stored_path).resolve()
    if not path.is_relative_to(files_dir):
        return
    try:
        path.unlink(missing_ok=True)
    except OSError:
        logger.warning("Deleted file %s stays on disk", path, exc_info=True)
        return
    _remove_empty_folders(path.parent, files_dir)


def _remove_empty_folders(folder: Path, files_dir: Path) -> None:
    while folder != files_dir and folder.is_relative_to(files_dir):
        try:
            folder.rmdir()
        except OSError:
            return
        folder = folder.parent


def remove_derivatives(paths: Paths, pattern_id: int, image_ids: set[int]) -> None:
    for image_id in image_ids:
        for size in DERIVATIVE_SIZES:
            try:
                paths.image_derivative(pattern_id, image_id, size).unlink(missing_ok=True)
            except OSError:
                logger.warning("Preview of deleted image %d stays on disk", image_id, exc_info=True)


def _remove_page_preview(paths: Paths, pattern_id: int, file_id: int) -> None:
    try:
        paths.page_preview(pattern_id, file_id).unlink(missing_ok=True)
    except OSError:
        logger.warning("Page preview of deleted file %d stays on disk", file_id, exc_info=True)
