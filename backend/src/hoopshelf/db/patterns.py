import sqlite3
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime

from hoopshelf.naturalsort import natural_sort_key
from hoopshelf.search.query import SearchQuery, search_filter


def path_order_key(stored_path: str) -> tuple:
    """Natural, case-insensitive order of stored paths."""
    return natural_sort_key(stored_path), stored_path


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="microseconds")


def insert_pattern(
    conn: sqlite3.Connection,
    *,
    title: str,
    folder_name: str,
    title_suggestion: str,
    title_suggestion_source: str,
    title_suggestion_detail: str,
    file_sorting_version: int,
    pattern_id: int | None = None,
) -> int:
    """Insert a pattern to review; `pattern_id` is one that `reserve_pattern_ids` gave out."""
    now = _now()
    cursor = conn.execute(
        "INSERT INTO patterns (id, title, status, folder_name,"
        " title_suggestion, title_suggestion_source, title_suggestion_detail,"
        " file_sorting_version, created_at, updated_at)"
        " VALUES (?, ?, 'to_review', ?, ?, ?, ?, ?, ?, ?)",
        (
            pattern_id,
            title,
            folder_name,
            title_suggestion,
            title_suggestion_source,
            title_suggestion_detail,
            file_sorting_version,
            now,
            now,
        ),
    )
    return cursor.lastrowid


def reserve_pattern_ids(conn: sqlite3.Connection, count: int) -> list[int]:
    """Ids no other pattern gets, for patterns whose folders are written before their rows."""
    conn.execute("UPDATE sqlite_sequence SET seq = seq + ? WHERE name = 'patterns'", (count,))
    last = conn.execute("SELECT seq FROM sqlite_sequence WHERE name = 'patterns'").fetchone()["seq"]
    return list(range(last - count + 1, last + 1))


def insert_zip(
    conn: sqlite3.Connection,
    *,
    pattern_id: int,
    name: str,
    size_bytes: int,
    sha256: str,
    uploaded_at: str | None = None,
) -> int:
    cursor = conn.execute(
        "INSERT INTO pattern_zips (pattern_id, name, size_bytes, sha256, uploaded_at)"
        " VALUES (?, ?, ?, ?, ?)",
        (pattern_id, name, size_bytes, sha256, uploaded_at or _now()),
    )
    return cursor.lastrowid


def list_zips(conn: sqlite3.Connection, pattern_id: int) -> list[sqlite3.Row]:
    """The ZIPs the files of the pattern came in, the main one first."""
    return conn.execute(
        "SELECT * FROM pattern_zips WHERE pattern_id = ? ORDER BY id", (pattern_id,)
    ).fetchall()


def count_other_patterns_with_zip(
    conn: sqlite3.Connection, zip_sha256: str, pattern_id: int
) -> int:
    return conn.execute(
        "SELECT COUNT(*) FROM pattern_zips WHERE sha256 = ? AND pattern_id <> ?",
        (zip_sha256, pattern_id),
    ).fetchone()[0]


def mark_zip_partial(conn: sqlite3.Connection, zip_id: int) -> None:
    conn.execute("UPDATE pattern_zips SET is_partial = 1 WHERE id = ?", (zip_id,))


def count_patterns_with_zip(conn: sqlite3.Connection, zip_sha256: str) -> int:
    return conn.execute(
        "SELECT COUNT(*) FROM pattern_zips WHERE sha256 = ?", (zip_sha256,)
    ).fetchone()[0]


def copy_row(
    conn: sqlite3.Connection, table: str, row: sqlite3.Row, changes: Mapping[str, object]
) -> int:
    """Insert a copy of the row with some values changed; returns the id of the copy."""
    values = {**dict(row), **changes}
    del values["id"]
    columns = ", ".join(values)
    marks = ", ".join("?" for _ in values)
    return conn.execute(
        f"INSERT INTO {table} ({columns}) VALUES ({marks})", tuple(values.values())
    ).lastrowid


def set_folder_name(conn: sqlite3.Connection, pattern_id: int, folder_name: str) -> None:
    conn.execute("UPDATE patterns SET folder_name = ? WHERE id = ?", (folder_name, pattern_id))


def insert_design(
    conn: sqlite3.Connection,
    *,
    pattern_id: int,
    name: str,
    width_mm: float | None = None,
    height_mm: float | None = None,
    stitch_count: int | None = None,
    color_count: int | None = None,
) -> int:
    cursor = conn.execute(
        "INSERT INTO designs (pattern_id, name, width_mm, height_mm, stitch_count, color_count)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (pattern_id, name, width_mm, height_mm, stitch_count, color_count),
    )
    return cursor.lastrowid


def set_preview_source(conn: sqlite3.Connection, design_id: int, file_id: int | None) -> None:
    conn.execute("UPDATE designs SET preview_source_file_id = ? WHERE id = ?", (file_id, design_id))


DESIGN_NAME_MAX_LENGTH = 120
DESIGN_COMMENT_MAX_LENGTH = 2000
DESIGN_COLUMNS = frozenset(
    {
        "name",
        "comment",
        "width_mm",
        "height_mm",
        "stitch_count",
        "color_count",
        "preview_source_file_id",
    }
)


def get_design(conn: sqlite3.Connection, design_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM designs WHERE id = ?", (design_id,)).fetchone()


def update_design(conn: sqlite3.Connection, design_id: int, values: Mapping[str, object]) -> None:
    unknown = set(values) - DESIGN_COLUMNS
    if unknown:
        raise ValueError(f"Columns that cannot be edited: {sorted(unknown)}")
    assignments = ", ".join(f"{column} = ?" for column in values)
    conn.execute(f"UPDATE designs SET {assignments} WHERE id = ?", (*values.values(), design_id))


def delete_design(conn: sqlite3.Connection, design_id: int) -> None:
    """Delete the design with its stitch image; its files stay without a design."""
    conn.execute("DELETE FROM designs WHERE id = ?", (design_id,))


def insert_file(
    conn: sqlite3.Connection,
    *,
    pattern_id: int,
    kind: str,
    name: str,
    original_path: str,
    stored_path: str,
    size_bytes: int,
    sha256: str,
    design_id: int | None = None,
    file_format: str | None = None,
    extracted_text: str | None = None,
    heading: str | None = None,
    page_count: int | None = None,
    zip_sha256: str | None = None,
) -> int:
    cursor = conn.execute(
        "INSERT INTO files (pattern_id, design_id, kind, format, name, original_path, stored_path,"
        " size_bytes, sha256, extracted_text, heading, page_count, zip_sha256)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            pattern_id,
            design_id,
            kind,
            file_format,
            name,
            original_path,
            stored_path,
            size_bytes,
            sha256,
            extracted_text,
            heading,
            page_count,
            zip_sha256,
        ),
    )
    return cursor.lastrowid


def set_refresh_pending(conn: sqlite3.Connection, design_id: int, pending: bool) -> None:
    """Mark a design whose preview a correction still has to draw, or clear that mark."""
    conn.execute("UPDATE designs SET refresh_pending = ? WHERE id = ?", (int(pending), design_id))


def list_designs_pending_refresh(conn: sqlite3.Connection, limit: int) -> list[int]:
    rows = conn.execute(
        "SELECT id FROM designs WHERE refresh_pending = 1 ORDER BY id LIMIT ?", (limit,)
    )
    return [row["id"] for row in rows]


def get_file(conn: sqlite3.Connection, file_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM files WHERE id = ?", (file_id,)).fetchone()


def list_design_files(conn: sqlite3.Connection, design_id: int) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM files WHERE design_id = ? ORDER BY id", (design_id,)
    ).fetchall()


def set_file_name(conn: sqlite3.Connection, file_id: int, *, name: str, stored_path: str) -> None:
    conn.execute(
        "UPDATE files SET name = ?, stored_path = ?, is_renamed = 1 WHERE id = ?",
        (name, stored_path, file_id),
    )


def set_file_design(
    conn: sqlite3.Connection, file_id: int, design_id: int | None, file_format: str | None
) -> None:
    conn.execute(
        "UPDATE files SET design_id = ?, format = ? WHERE id = ?", (design_id, file_format, file_id)
    )


def sort_file_into_design(
    conn: sqlite3.Connection,
    file_id: int,
    *,
    kind: str,
    file_format: str | None,
    design_id: int | None,
) -> None:
    """Change what a file counts as; a file that is no photo any more loses its image."""
    conn.execute(
        "UPDATE files SET kind = ?, format = ?, design_id = ? WHERE id = ?",
        (kind, file_format, design_id, file_id),
    )
    if kind != "image":
        conn.execute("DELETE FROM images WHERE file_id = ?", (file_id,))


def list_patterns_with_outdated_sorting(
    conn: sqlite3.Connection, file_sorting_version: int
) -> list[int]:
    """Patterns whose files older rules sorted into designs, the newest first."""
    rows = conn.execute(
        "SELECT id FROM patterns WHERE file_sorting_version < ? ORDER BY id DESC",
        (file_sorting_version,),
    )
    return [row["id"] for row in rows]


def set_file_sorting_version(
    conn: sqlite3.Connection, pattern_id: int, file_sorting_version: int
) -> None:
    conn.execute(
        "UPDATE patterns SET file_sorting_version = ? WHERE id = ?",
        (file_sorting_version, pattern_id),
    )


def delete_file_row(conn: sqlite3.Connection, file_id: int) -> None:
    """Delete the file; the image of a photo goes with it."""
    conn.execute("DELETE FROM files WHERE id = ?", (file_id,))


def list_pdfs_with_outdated_page_preview(
    conn: sqlite3.Connection, drawing_version: int
) -> list[int]:
    """PDF instructions whose first page this version has not tried to draw, the newest first."""
    rows = conn.execute(
        "SELECT id FROM files WHERE kind = 'instruction' AND name LIKE '%.pdf'"
        " AND page_drawing_version < ? ORDER BY id DESC",
        (drawing_version,),
    )
    return [row["id"] for row in rows]


def set_page_preview(
    conn: sqlite3.Connection,
    file_id: int,
    size_px: tuple[int, int] | None,
    *,
    drawing_version: int,
) -> None:
    """Store the size of the drawn first page, or None for a page that cannot be drawn."""
    width_px, height_px = size_px or (None, None)
    conn.execute(
        "UPDATE files SET page_drawing_version = ?, page_preview_width_px = ?,"
        " page_preview_height_px = ? WHERE id = ?",
        (drawing_version, width_px, height_px, file_id),
    )


def forget_page_previews(conn: sqlite3.Connection, pattern_id: int) -> None:
    conn.execute(
        "UPDATE files SET page_drawing_version = 0, page_preview_width_px = NULL,"
        " page_preview_height_px = NULL WHERE pattern_id = ?",
        (pattern_id,),
    )


def insert_image(
    conn: sqlite3.Connection,
    *,
    pattern_id: int,
    kind: str,
    file_id: int | None = None,
    design_id: int | None = None,
    drawing_version: int = 1,
) -> int:
    cursor = conn.execute(
        "INSERT INTO images (pattern_id, kind, file_id, design_id, drawing_version)"
        " VALUES (?, ?, ?, ?, ?)",
        (pattern_id, kind, file_id, design_id, drawing_version),
    )
    return cursor.lastrowid


def get_image(conn: sqlite3.Connection, image_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM images WHERE id = ?", (image_id,)).fetchone()


def set_image_hidden(conn: sqlite3.Connection, image_id: int, hidden: bool) -> None:
    conn.execute("UPDATE images SET is_hidden = ? WHERE id = ?", (int(hidden), image_id))


def delete_image(conn: sqlite3.Connection, image_id: int) -> None:
    conn.execute("DELETE FROM images WHERE id = ?", (image_id,))


def bump_image_version(conn: sqlite3.Connection, image_id: int, *, drawing_version: int) -> None:
    conn.execute(
        "UPDATE images SET version = version + 1, drawing_version = ? WHERE id = ?",
        (drawing_version, image_id),
    )


def list_designs_with_outdated_drawing(conn: sqlite3.Connection, drawing_version: int) -> list[int]:
    """Designs whose preview an older version of the drawing made, the newest first."""
    rows = conn.execute(
        "SELECT design_id FROM images WHERE kind = 'stitch' AND drawing_version < ?"
        " ORDER BY id DESC",
        (drawing_version,),
    )
    return [row["design_id"] for row in rows]


def set_drawing_version(conn: sqlite3.Connection, image_id: int, drawing_version: int) -> None:
    conn.execute("UPDATE images SET drawing_version = ? WHERE id = ?", (drawing_version, image_id))


def get_stitch_image(conn: sqlite3.Connection, design_id: int) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM images WHERE design_id = ? AND kind = 'stitch' ORDER BY id DESC",
        (design_id,),
    ).fetchone()


def delete_images(conn: sqlite3.Connection, pattern_id: int) -> None:
    conn.execute("UPDATE patterns SET cover_image_id = NULL WHERE id = ?", (pattern_id,))
    conn.execute("DELETE FROM images WHERE pattern_id = ?", (pattern_id,))


def get_pattern(conn: sqlite3.Connection, pattern_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM patterns WHERE id = ?", (pattern_id,)).fetchone()


def list_designs(conn: sqlite3.Connection, pattern_id: int) -> list[sqlite3.Row]:
    rows = conn.execute("SELECT * FROM designs WHERE pattern_id = ?", (pattern_id,)).fetchall()
    return sorted(rows, key=lambda row: (natural_sort_key(row["name"]), row["name"], row["id"]))


def list_files(conn: sqlite3.Connection, pattern_id: int) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM files WHERE pattern_id = ? ORDER BY id", (pattern_id,)
    ).fetchall()


def list_images(conn: sqlite3.Connection, pattern_id: int) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM images WHERE pattern_id = ? ORDER BY id", (pattern_id,)
    ).fetchall()


def set_cover(conn: sqlite3.Connection, pattern_id: int, image_id: int | None) -> None:
    conn.execute("UPDATE patterns SET cover_image_id = ? WHERE id = ?", (image_id, pattern_id))


def touch_pattern(conn: sqlite3.Connection, pattern_id: int) -> None:
    conn.execute("UPDATE patterns SET updated_at = ? WHERE id = ?", (_now(), pattern_id))


EDITABLE_COLUMNS = frozenset(
    {"title", "folder_name", "category_id", "notes", "cover_image_id", "status", "kept_as_set"}
)


def update_pattern(conn: sqlite3.Connection, pattern_id: int, values: Mapping[str, object]) -> None:
    unknown = set(values) - EDITABLE_COLUMNS
    if unknown:
        raise ValueError(f"Columns that cannot be edited: {sorted(unknown)}")
    assignments = "".join(f"{column} = ?, " for column in values)
    conn.execute(
        f"UPDATE patterns SET {assignments}updated_at = ? WHERE id = ?",
        (*values.values(), _now(), pattern_id),
    )


def can_be_cover(conn: sqlite3.Connection, image_id: int, pattern_id: int) -> bool:
    """Whether the image belongs to the pattern and is not hidden."""
    return (
        conn.execute(
            "SELECT 1 FROM images WHERE id = ? AND pattern_id = ? AND is_hidden = 0",
            (image_id, pattern_id),
        ).fetchone()
        is not None
    )


def delete_pattern_rows(conn: sqlite3.Connection, pattern_id: int) -> None:
    """Delete the pattern with its index row and the tags no other pattern uses."""
    # Imported here because both modules import this one.
    from hoopshelf.db.taxonomy import delete_unused_tags
    from hoopshelf.search.index import remove_from_index

    remove_from_index(conn, pattern_id)
    conn.execute("DELETE FROM patterns WHERE id = ?", (pattern_id,))
    delete_unused_tags(conn)


def add_folder_tombstone(conn: sqlite3.Connection, folder_name: str) -> None:
    """Record that the library folder belongs to a deleted pattern and may be removed."""
    conn.execute("INSERT OR IGNORE INTO deleted_folders (folder_name) VALUES (?)", (folder_name,))


def remove_folder_tombstone(conn: sqlite3.Connection, folder_name: str) -> None:
    conn.execute("DELETE FROM deleted_folders WHERE folder_name = ?", (folder_name,))


def list_folder_tombstones(conn: sqlite3.Connection) -> list[str]:
    return [row[0] for row in conn.execute("SELECT folder_name FROM deleted_folders")]


def choose_default_cover(conn: sqlite3.Connection, pattern_id: int) -> int | None:
    """The first photo, else the first stitch preview in design order.

    Photos go in path order, those of the ZIP before those someone added.
    """
    photos = conn.execute(
        "SELECT images.id, files.stored_path, files.zip_sha256 FROM images JOIN files ON files.id = images.file_id"
        " WHERE images.pattern_id = ? AND images.kind = 'photo' AND images.is_hidden = 0",
        (pattern_id,),
    ).fetchall()
    if photos:
        return min(
            photos,
            key=lambda row: (row["zip_sha256"] is None, path_order_key(row["stored_path"])),
        )["id"]
    stitch_image_by_design = {
        row["design_id"]: row["id"]
        for row in conn.execute(
            "SELECT id, design_id FROM images WHERE pattern_id = ? AND kind = 'stitch'"
            " ORDER BY id DESC",
            (pattern_id,),
        )
    }
    return next(
        (
            stitch_image_by_design[design["id"]]
            for design in list_designs(conn, pattern_id)
            if design["id"] in stitch_image_by_design
        ),
        None,
    )


_PATTERN_ORDERS = {
    "newest": "patterns.created_at DESC, patterns.id DESC",
    "oldest": "patterns.created_at ASC, patterns.id ASC",
    "title_asc": "hoopshelf_fold(patterns.title) ASC, patterns.title ASC, patterns.id ASC",
    "title_desc": "hoopshelf_fold(patterns.title) DESC, patterns.title DESC, patterns.id DESC",
}


def list_pattern_ids(
    conn: sqlite3.Connection,
    *,
    sort: str,
    limit: int,
    offset: int,
    status: str | None = None,
    category_id: int | None = None,
    tag_ids: Sequence[int] = (),
    search: SearchQuery | None = None,
) -> tuple[list[int], int]:
    """The ids of one page of patterns in the chosen order, and the number of all matching patterns.

    The matching ids are read once and the page is cut from them, so a search scans the index once.
    """
    conditions: list[str] = []
    parameters: list[object] = []
    if status is not None:
        conditions.append("patterns.status = ?")
        parameters.append(status)
    if category_id is not None:
        conditions.append("patterns.category_id = ?")
        parameters.append(category_id)
    for tag_id in tag_ids:
        conditions.append(
            "EXISTS (SELECT 1 FROM pattern_tags"
            " WHERE pattern_tags.pattern_id = patterns.id AND pattern_tags.tag_id = ?)"
        )
        parameters.append(tag_id)
    if search is not None:
        fragment, search_parameters = search_filter(search)
        conditions.append(f"patterns.id IN (SELECT rowid FROM pattern_search WHERE {fragment})")
        parameters.extend(search_parameters)
    where = " AND ".join(conditions) or "1"
    matching_ids = [
        row["id"]
        for row in conn.execute(
            f"SELECT patterns.id FROM patterns WHERE {where} ORDER BY {_PATTERN_ORDERS[sort]}",
            parameters,
        )
    ]
    return matching_ids[offset : offset + limit], len(matching_ids)
