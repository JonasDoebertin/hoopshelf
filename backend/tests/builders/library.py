"""A large library written straight into the database, without files on disk."""

import hashlib
import sqlite3

from hoopshelf.db.patterns import (
    insert_design,
    insert_file,
    insert_image,
    insert_pattern,
    insert_zip,
    set_cover,
)
from hoopshelf.db.taxonomy import get_or_create_category, set_pattern_tags
from hoopshelf.ingest.sorting import FILE_SORTING_VERSION
from hoopshelf.search.index import reindex_pattern

DESIGNS_PER_PATTERN = 8
EMBROIDERY_FORMATS = ("EXP", "PES")
PHOTOS_PER_PATTERN = 6
"""With one instruction and one licence text, eight designs come to 24 files."""

_MOTIFS = ("Fox", "Owl", "Rose", "Anchor", "Gnome", "Tulip", "Deer", "Leaf", "Star", "Heart")
_CATEGORIES = ("Animals", "Flowers", "Seasons", "Christmas", "Fonts", "Baby")
_TAGS = ("leaf", "gift", "baby", "autumn", "kids", "applique", "towel", "freestanding lace")
_INSTRUCTION_WORDS = (
    "Stickvlies",
    "einspannen",
    "Garnfarbe",
    "Rahmen",
    "Stoff",
    "Applikation",
    "zuschneiden",
    "Reihenfolge",
)
_INSTRUCTION_WORD_COUNT = 600
DUPLICATE_DISTANCE = 250
"""Pattern n carries the same embroidery files as pattern n + 250, as a re-sold set would."""


def seed_patterns(conn: sqlite3.Connection, count: int) -> None:
    """Insert `count` patterns with eight designs and 24 files each, and index them."""
    for number in range(count):
        seed_pattern(conn, number)


def seed_pattern(
    conn: sqlite3.Connection, number: int, *, design_count: int = DESIGNS_PER_PATTERN
) -> int:
    motif = _MOTIFS[number % len(_MOTIFS)]
    title = f"{motif} set {number}"
    pattern_id = insert_pattern(
        conn,
        title=title,
        folder_name=f"{title} ({number})",
        title_suggestion=title,
        title_suggestion_source="zip_name",
        title_suggestion_detail=f"{motif.lower()}_{number}.zip",
        file_sorting_version=FILE_SORTING_VERSION,
    )
    insert_zip(
        conn,
        pattern_id=pattern_id,
        name=f"{motif.lower()}_{number}.zip",
        size_bytes=4_000_000,
        sha256=_digest("zip", number),
    )
    for design_number in range(design_count):
        design_name = f"{motif}_{design_number + 1}_{100 + 30 * (design_number % 3)}"
        design_id = insert_design(
            conn,
            pattern_id=pattern_id,
            name=design_name,
            width_mm=100.0,
            height_mm=90.0,
            stitch_count=12_000,
            color_count=5,
        )
        for file_format in EMBROIDERY_FORMATS:
            file_name = f"{design_name}.{file_format.lower()}"
            file_id = insert_file(
                conn,
                pattern_id=pattern_id,
                design_id=design_id,
                kind="embroidery",
                file_format=file_format,
                name=file_name,
                original_path=file_name,
                stored_path=file_name,
                size_bytes=40_000,
                sha256=_digest(file_name, number % DUPLICATE_DISTANCE),
            )
            if file_format == EMBROIDERY_FORMATS[0]:
                conn.execute(
                    "UPDATE designs SET preview_source_file_id = ? WHERE id = ?",
                    (file_id, design_id),
                )
        insert_image(conn, pattern_id=pattern_id, kind="stitch", design_id=design_id)
    photo_ids = [_add_photo(conn, pattern_id, number, photo) for photo in range(PHOTOS_PER_PATTERN)]
    _add_document(
        conn, pattern_id, number, "Anleitung.pdf", "instruction", _instruction_text(number)
    )
    _add_document(conn, pattern_id, number, "Lizenz.txt", "other", None)
    set_cover(conn, pattern_id, photo_ids[0])
    category_id, _ = get_or_create_category(conn, _CATEGORIES[number % len(_CATEGORIES)])
    conn.execute("UPDATE patterns SET category_id = ? WHERE id = ?", (category_id, pattern_id))
    set_pattern_tags(conn, pattern_id, [_TAGS[number % len(_TAGS)], _TAGS[number % 3]])
    reindex_pattern(conn, pattern_id)
    return pattern_id


def _add_photo(conn: sqlite3.Connection, pattern_id: int, number: int, photo: int) -> int:
    name = f"Vorschau_{photo + 1}.jpg"
    file_id = insert_file(
        conn,
        pattern_id=pattern_id,
        kind="image",
        name=name,
        original_path=name,
        stored_path=name,
        size_bytes=300_000,
        sha256=_digest(name, number),
    )
    return insert_image(conn, pattern_id=pattern_id, kind="photo", file_id=file_id)


def _add_document(
    conn: sqlite3.Connection,
    pattern_id: int,
    number: int,
    name: str,
    kind: str,
    text: str | None,
) -> None:
    insert_file(
        conn,
        pattern_id=pattern_id,
        kind=kind,
        name=name,
        original_path=name,
        stored_path=name,
        size_bytes=200_000,
        sha256=_digest(name, number),
        extracted_text=text,
        heading=None if text is None else "Stickanleitung",
        page_count=None if text is None else 4,
    )


def _instruction_text(number: int) -> str:
    words = [
        _INSTRUCTION_WORDS[(number + position) % len(_INSTRUCTION_WORDS)]
        for position in range(_INSTRUCTION_WORD_COUNT)
    ]
    if number % 5 == 0:
        words[_INSTRUCTION_WORD_COUNT // 2] = "Leaf"
    return " ".join(words)


def _digest(name: str, number: int) -> str:
    return hashlib.sha256(f"{number}/{name}".encode()).hexdigest()
