"""Redraws the stitch previews an older version of the drawing made.

Runs in the background after a start, so the first start after an update brings the previews
of the whole library up to date. Only the pictures change: measurements, preview sources and
the time a pattern was last changed stay as they are.
"""

import logging
import sqlite3
import threading
import time
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from hoopshelf.db.connection import connect, transaction
from hoopshelf.db.patterns import (
    bump_image_version,
    get_design,
    get_file,
    get_pattern,
    get_stitch_image,
    list_designs_with_outdated_drawing,
    set_drawing_version,
)
from hoopshelf.ingest.corrections import (
    discard_derivatives,
    draw_derivatives,
    move_derivatives_into_place,
)
from hoopshelf.ingest.library import pattern_folder_state
from hoopshelf.paths import Paths
from hoopshelf.previews.embroidery import STITCH_DRAWING_VERSION, load_pattern

_STOP_JOIN_SECONDS = 2.0

logger = logging.getLogger(__name__)


class PreviewRedrawing:
    def __init__(self, paths: Paths) -> None:
        self._paths = paths
        self._stop_event = threading.Event()
        self._thread = threading.Thread(target=self._run, name="hoopshelf-redraw", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        self.join(_STOP_JOIN_SECONDS)

    def join(self, timeout: float) -> None:
        if self._thread.ident is not None:
            self._thread.join(timeout)

    def _run(self) -> None:
        try:
            with closing(connect(self._paths.db_file)) as conn:
                redraw_outdated_previews(conn, self._paths, self._stop_event)
        except Exception:
            logger.exception("Redrawing outdated previews failed")


def redraw_outdated_previews(
    conn: sqlite3.Connection, paths: Paths, stop_event: threading.Event
) -> None:
    """Redraw one preview after the other, resting as long as each one took.

    The rests keep the app quick while a large library is redrawn.
    """
    for design_id in list_designs_with_outdated_drawing(conn, STITCH_DRAWING_VERSION):
        if stop_event.is_set():
            return
        started = time.monotonic()
        try:
            _redraw(conn, paths, design_id)
        except Exception:
            logger.warning("Design %d keeps its old preview", design_id, exc_info=True)
        stop_event.wait(time.monotonic() - started)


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
    if pattern_folder_state(conn, paths, pattern["id"], pattern["folder_name"]) != "in_place":
        return None
    return _Preview(
        pattern_id=pattern["id"],
        image_id=image["id"],
        image_version=image["version"],
        source=paths.pattern_files_dir(pattern["folder_name"]) / file["stored_path"],
    )
