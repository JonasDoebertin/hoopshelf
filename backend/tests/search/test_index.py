from hoopshelf.db.connection import transaction
from hoopshelf.search.index import reindex_pattern, remove_from_index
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
