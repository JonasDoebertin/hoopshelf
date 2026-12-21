from contextlib import closing

from hoopshelf.db.connection import connect, transaction
from hoopshelf.main import prepare_storage
from hoopshelf.search.index import (
    SEARCH_INDEX_VERSION,
    rebuild_outdated_search_index,
    reindex_pattern,
    remove_from_index,
)
from tests.builders.rows import add_design, add_file, add_pattern


def index_rows(conn):
    return conn.execute("SELECT rowid, * FROM pattern_search").fetchall()


def add_category_and_tags(conn, pattern_id):
    category_id = conn.execute("INSERT INTO categories (name) VALUES ('Herbst')").lastrowid
    conn.execute(
        "UPDATE patterns SET category_id = ?, notes = ? WHERE id = ?",
        (category_id, "Für Kissen", pattern_id),
    )
    for name in ("Natur", "Blätter"):
        tag_id = conn.execute("INSERT INTO tags (name) VALUES (?)", (name,)).lastrowid
        conn.execute(
            "INSERT INTO pattern_tags (pattern_id, tag_id) VALUES (?, ?)", (pattern_id, tag_id)
        )


def test_row_holds_every_searchable_field(conn):
    with transaction(conn):
        pattern_id = add_pattern(conn, title="Autumn Leaves")
        add_category_and_tags(conn, pattern_id)
        add_design(conn, pattern_id, "eiche 10", comment="Mit Glitzergarn")
        add_design(conn, pattern_id, "eiche 2")
        add_file(conn, pattern_id, "a.pdf", kind="instruction", extracted_text="Leinen")
        add_file(conn, pattern_id, "b.PDF", kind="instruction", extracted_text="Vlies")
        add_file(conn, pattern_id, "c.docx", kind="instruction", extracted_text="Rahmen")
        add_file(conn, pattern_id, "d.doc", kind="instruction")

        reindex_pattern(conn, pattern_id)

    (row,) = index_rows(conn)
    assert dict(row) == {
        "rowid": pattern_id,
        "title": "Autumn Leaves",
        "category": "Herbst",
        "tags": "Blätter\nNatur",
        "design_names": "eiche 2\neiche 10",
        "notes": "Für Kissen",
        "design_comments": "Mit Glitzergarn",
        "pdf_text": "Leinen\nVlies",
        "docx_text": "Rahmen",
    }


def test_pattern_without_category_tags_or_documents_has_empty_fields(conn):
    with transaction(conn):
        pattern_id = add_pattern(conn, title="Fox")
        reindex_pattern(conn, pattern_id)

    (row,) = index_rows(conn)
    assert row["title"] == "Fox"
    assert [row[column] for column in ("category", "tags", "design_names", "pdf_text")] == [
        "",
        "",
        "",
        "",
    ]


def test_reindexing_replaces_the_row(conn):
    with transaction(conn):
        pattern_id = add_pattern(conn, title="Fox")
        reindex_pattern(conn, pattern_id)
        conn.execute("UPDATE patterns SET title = 'Wolf' WHERE id = ?", (pattern_id,))
        reindex_pattern(conn, pattern_id)

    assert [(row["rowid"], row["title"]) for row in index_rows(conn)] == [(pattern_id, "Wolf")]


def test_removed_pattern_has_no_row(conn):
    with transaction(conn):
        kept = add_pattern(conn, title="Fox")
        removed = add_pattern(conn, title="Wolf")
        reindex_pattern(conn, kept)
        reindex_pattern(conn, removed)
        remove_from_index(conn, removed)

    assert [row["rowid"] for row in index_rows(conn)] == [kept]


def test_compatibility_forms_and_soft_hyphens_are_normalized(conn):
    with transaction(conn):
        pattern_id = add_pattern(conn, title="ﬁsh")
        conn.execute(
            "UPDATE patterns SET notes = ? WHERE id = ?", ("ﬁnish die Stick\u00addatei", pattern_id)
        )
        add_design(conn, pattern_id, "ＨＢ ﬂower")
        reindex_pattern(conn, pattern_id)

    (row,) = index_rows(conn)
    assert (row["title"], row["notes"], row["design_names"]) == (
        "fish",
        "finish die Stickdatei",
        "HB flower",
    )


def index_version(conn):
    row = conn.execute("SELECT value FROM settings WHERE key = 'search_index_version'").fetchone()
    return None if row is None else int(row["value"])


def add_stale_index_row(conn, notes):
    with transaction(conn):
        pattern_id = add_pattern(conn, title="Fox")
        conn.execute("UPDATE patterns SET notes = ? WHERE id = ?", (notes, pattern_id))
        conn.execute(
            "INSERT INTO pattern_search (rowid, title, notes) VALUES (?, 'Fox', ?)",
            (pattern_id, notes),
        )
    return pattern_id


def test_an_index_built_before_normalization_is_rebuilt_once(conn):
    add_stale_index_row(conn, "ﬁnish")

    with transaction(conn):
        assert rebuild_outdated_search_index(conn) is True

    assert [row["notes"] for row in index_rows(conn)] == ["finish"]
    assert index_version(conn) == SEARCH_INDEX_VERSION
    with transaction(conn):
        assert rebuild_outdated_search_index(conn) is False


def test_an_up_to_date_index_is_left_alone(conn):
    with transaction(conn):
        rebuild_outdated_search_index(conn)
    add_stale_index_row(conn, "ﬁnish")

    with transaction(conn):
        assert rebuild_outdated_search_index(conn) is False

    assert [row["notes"] for row in index_rows(conn)] == ["ﬁnish"]


def test_startup_brings_the_index_up_to_date(paths):
    prepare_storage(paths)

    with closing(connect(paths.db_file)) as conn:
        assert index_version(conn) == SEARCH_INDEX_VERSION
