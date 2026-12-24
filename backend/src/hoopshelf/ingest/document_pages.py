"""The picture of the first page of a PDF instruction, kept next to the other previews."""

import os
import secrets
import sqlite3

from hoopshelf.db.connection import transaction
from hoopshelf.db.patterns import get_file, get_pattern, set_page_preview
from hoopshelf.paths import Paths
from hoopshelf.previews.pdf_page import PAGE_DRAWING_VERSION, draw_first_page


def draw_page_preview(conn: sqlite3.Connection, paths: Paths, file_id: int) -> None:
    """Draw the first page of a PDF and store the outcome, so a file is tried only once.

    Must run outside any transaction. Nothing is stored for a file that was deleted or moved
    away in the meantime.
    """
    file = get_file(conn, file_id)
    pattern = file and get_pattern(conn, file["pattern_id"])
    if not pattern:
        return
    source = paths.pattern_files_dir(pattern["folder_name"]) / file["stored_path"]
    target = paths.page_preview(pattern["id"], file_id)
    temporary = target.with_name(f".{target.stem}-{secrets.token_hex(8)}{target.suffix}")
    try:
        size = draw_first_page(source, temporary)
        if size is None and not source.is_file():
            return
        with transaction(conn):
            current = get_file(conn, file_id)
            if current is None or current["sha256"] != file["sha256"]:
                return
            set_page_preview(conn, file_id, size, drawing_version=PAGE_DRAWING_VERSION)
            if size is None:
                target.unlink(missing_ok=True)
            else:
                os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)
