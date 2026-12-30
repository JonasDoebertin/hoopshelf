"""Redraws the stitch previews and PDF pages an older version of the drawing made.

Runs in the background after a start, so the first start after an update brings the previews
of the whole library up to date. Only the pictures change: measurements, preview sources and
the time a pattern was last changed stay as they are.
"""

import sqlite3
import threading
from dataclasses import dataclass
from pathlib import Path

from hoopshelf.db.connection import transaction
from hoopshelf.db.patterns import (
    bump_image_version,
    get_design,
    get_file,
    get_pattern,
    get_stitch_image,
    list_designs_with_outdated_drawing,
    list_pdfs_with_outdated_page_preview,
    set_drawing_version,
)
from hoopshelf.ingest.background import one_at_a_time
from hoopshelf.ingest.corrections import (
    discard_derivatives,
    draw_derivatives,
    move_derivatives_into_place,
)
from hoopshelf.ingest.document_pages import draw_page_preview
from hoopshelf.ingest.library import pattern_folder_state
from hoopshelf.paths import Paths
from hoopshelf.previews.embroidery import STITCH_DRAWING_VERSION, load_pattern
from hoopshelf.previews.pdf_page import PAGE_DRAWING_VERSION


def redraw_outdated_previews(
    conn: sqlite3.Connection, paths: Paths, stop_event: threading.Event
) -> None:
    one_at_a_time(
        list_designs_with_outdated_drawing(conn, STITCH_DRAWING_VERSION),
        lambda design_id: _redraw(conn, paths, design_id),
        stop_event,
        failure_message="Design %d keeps its old preview",
    )
    one_at_a_time(
        list_pdfs_with_outdated_page_preview(conn, PAGE_DRAWING_VERSION),
        lambda file_id: _redraw_page(conn, paths, file_id),
        stop_event,
        failure_message="PDF %d keeps its old page preview",
    )


def _redraw_page(conn: sqlite3.Connection, paths: Paths, file_id: int) -> None:
    """Draw the page of a PDF, or leave it for the next start while a job holds its pattern."""
    file = get_file(conn, file_id)
    pattern = file and get_pattern(conn, file["pattern_id"])
    if pattern and _is_in_place(conn, paths, pattern):
        draw_page_preview(conn, paths, file_id)


@dataclass(frozen=True)
class _Preview:
    """A stitch preview and the file it shows; a new drawing is valid while this still holds."""

    pattern_id: int
    image_id: int
    image_version: int
    source: Path


def _redraw(conn: sqlite3.Connection, paths: Paths, design_id: int) -> None:
    """Redraw the preview of a design, or leave it when a job or a correction gets in between.

    The preview counts as redrawn before its file is parsed: files are untrusted, so one that
    fails or stops the process is never parsed again.
    """
    with transaction(conn):
        preview = _find_preview(conn, paths, design_id)
        if preview is None:
            return
        set_drawing_version(conn, preview.image_id, STITCH_DRAWING_VERSION)
    embroidery = load_pattern(preview.source)
    if embroidery is None:
        return
    derivatives = draw_derivatives(paths, preview.pattern_id, design_id, embroidery)
    if derivatives is None:
        return
    try:
        with transaction(conn):
            if _find_preview(conn, paths, design_id) == preview:
                bump_image_version(conn, preview.image_id, drawing_version=STITCH_DRAWING_VERSION)
                move_derivatives_into_place(
                    derivatives, paths, preview.pattern_id, preview.image_id
                )
    finally:
        discard_derivatives(derivatives)


def _find_preview(conn: sqlite3.Connection, paths: Paths, design_id: int) -> _Preview | None:
    design = get_design(conn, design_id)
    image = design and get_stitch_image(conn, design_id)
    file = (
        image
        and design["preview_source_file_id"]
        and get_file(conn, design["preview_source_file_id"])
    )
    if not file:
        return None
    pattern = get_pattern(conn, design["pattern_id"])
    if not _is_in_place(conn, paths, pattern):
        return None
    return _Preview(
        pattern_id=pattern["id"],
        image_id=image["id"],
        image_version=image["version"],
        source=paths.pattern_files_dir(pattern["folder_name"]) / file["stored_path"],
    )


def _is_in_place(conn: sqlite3.Connection, paths: Paths, pattern: sqlite3.Row) -> bool:
    return pattern_folder_state(conn, paths, pattern["id"], pattern["folder_name"]) == "in_place"
