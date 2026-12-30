"""Sorts the files of patterns older versions of the app took in by the rules of this one.

Runs in the background after a start. Names and paths in the database are enough, so no file is
read or moved. Only files without a design are touched, and each pattern once per version: what
someone moved by hand afterwards stays where it is. The time a pattern was last changed stays too.
"""

import sqlite3
import threading
from collections import defaultdict

from hoopshelf.db.connection import transaction
from hoopshelf.db.patterns import (
    get_pattern,
    list_files,
    list_patterns_with_outdated_sorting,
    set_file_design,
    set_file_sorting_version,
    sort_file_into_design,
)
from hoopshelf.ingest.background import one_at_a_time
from hoopshelf.ingest.classify import classify_file
from hoopshelf.ingest.companions import (
    EXP,
    DesignsByFileName,
    design_of_companion,
    format_of_other_file,
)
from hoopshelf.ingest.corrections import image_ids_of, keep_a_cover, remove_derivatives
from hoopshelf.ingest.instructions import DesignOfInstruction
from hoopshelf.ingest.library import pattern_folder_state
from hoopshelf.paths import Paths
from hoopshelf.search.index import reindex_pattern

FILE_SORTING_VERSION = 2
"""Raise it when the rules that sort files into designs change: the next start applies them.

A new rule gets a step of its own in `_sort_again`, so a pattern older rules already sorted only
goes through the new one.
"""


def sort_outdated_patterns(
    conn: sqlite3.Connection, paths: Paths, stop_event: threading.Event
) -> None:
    one_at_a_time(
        list_patterns_with_outdated_sorting(conn, FILE_SORTING_VERSION),
        lambda pattern_id: _sort_again(conn, paths, pattern_id),
        stop_event,
        failure_message="Pattern %d keeps its files as they are",
    )


def _sort_again(conn: sqlite3.Connection, paths: Paths, pattern_id: int) -> None:
    """Sort the files of a pattern, or leave it for the next start while a job works on it."""
    with transaction(conn):
        pattern = get_pattern(conn, pattern_id)
        if pattern is None:
            return
        if pattern_folder_state(conn, paths, pattern_id, pattern["folder_name"]) != "in_place":
            return
        images_before = image_ids_of(conn, pattern_id)
        files_of_zip: dict[str | None, list[sqlite3.Row]] = defaultdict(list)
        for file in list_files(conn, pattern_id):
            files_of_zip[file["zip_sha256"]].append(file)
        for files in files_of_zip.values():
            if pattern["file_sorting_version"] < 1:
                _recognize_embroidery_files(conn, files)
                _take_in_companions(conn, files)
            if pattern["file_sorting_version"] < 2:
                _take_in_instructions(conn, files)
        keep_a_cover(conn, pattern_id)
        reindex_pattern(conn, pattern_id)
        set_file_sorting_version(conn, pattern_id, FILE_SORTING_VERSION)
        removed_images = images_before - image_ids_of(conn, pattern_id)
    remove_derivatives(paths, pattern_id, removed_images)


def _recognize_embroidery_files(conn: sqlite3.Connection, files: list[sqlite3.Row]) -> None:
    """Files of formats an older version did not know join the design with their name."""
    designs = DesignsByFileName(
        (file["original_path"], file["design_id"])
        for file in files
        if file["kind"] == "embroidery" and file["design_id"] is not None
    )
    for file in files:
        kind, file_format = classify_file(file["name"])
        if file["design_id"] is None and file["kind"] == "other" and kind == "embroidery":
            sort_file_into_design(
                conn,
                file["id"],
                kind=kind,
                file_format=file_format,
                design_id=designs.in_any_folder(file["original_path"]),
            )


def _take_in_companions(conn: sqlite3.Connection, files: list[sqlite3.Row]) -> None:
    exp_files = DesignsByFileName(
        (file["original_path"], file["design_id"])
        for file in files
        if file["kind"] == "embroidery" and file["format"] == EXP and file["design_id"] is not None
    )
    for file in files:
        if file["design_id"] is not None:
            continue
        design_id = design_of_companion(exp_files, file["original_path"])
        if design_id is not None:
            sort_file_into_design(
                conn,
                file["id"],
                kind="other",
                file_format=format_of_other_file(file["name"]),
                design_id=design_id,
            )


def _take_in_instructions(conn: sqlite3.Connection, files: list[sqlite3.Row]) -> None:
    design_of = DesignOfInstruction(
        (file["original_path"], file["design_id"])
        for file in files
        if file["kind"] == "embroidery" and file["design_id"] is not None
    )
    for file in files:
        if file["kind"] != "instruction" or file["design_id"] is not None:
            continue
        design_id = design_of.find(file["original_path"])
        if design_id is not None:
            set_file_design(conn, file["id"], design_id, file["format"])
