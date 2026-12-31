import sqlite3

import pytest

from hoopshelf.db import migrate as migrate_module
from hoopshelf.db.connection import connect, transaction
from hoopshelf.db.migrate import migrate
from hoopshelf.db.patterns import list_patterns_with_outdated_sorting
from tests.builders.rows import add_design, add_pattern

EXPECTED_TABLES = {
    "settings",
    "sessions",
    "categories",
    "tags",
    "patterns",
    "pattern_zips",
    "pattern_tags",
    "designs",
    "files",
    "images",
    "jobs",
    "pattern_search",
    "deleted_folders",
}


NEWEST_VERSION = 15


def test_migrate_applies_every_migration_and_is_idempotent(tmp_path):
    conn = connect(tmp_path / "test.db")
    assert migrate(conn) == NEWEST_VERSION
    assert migrate(conn) == NEWEST_VERSION


def test_all_tables_exist(conn):
    names = {row["name"] for row in conn.execute("SELECT name FROM sqlite_master")}
    assert EXPECTED_TABLES <= names


def test_journal_mode_is_wal(conn):
    assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"


def test_foreign_keys_are_enforced(conn):
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO designs (pattern_id, name) VALUES (999, 'Orphan')")


def test_full_text_search_matches_substrings_and_ignores_diacritics(conn):
    conn.execute("INSERT INTO pattern_search (rowid, title) VALUES (1, 'Autumn Leaves')")
    conn.execute("INSERT INTO pattern_search (rowid, title) VALUES (2, 'Herbstblätter')")

    utumn = conn.execute("SELECT rowid FROM pattern_search WHERE pattern_search MATCH '\"utumn\"'")
    blatter = conn.execute(
        "SELECT title FROM pattern_search WHERE pattern_search MATCH '\"blatter\"'"
    )

    assert [row["rowid"] for row in utumn] == [1]
    assert [row["title"] for row in blatter] == ["Herbstblätter"]


def test_transaction_rolls_back_on_error(conn):
    with pytest.raises(RuntimeError), transaction(conn):
        conn.execute("INSERT INTO settings (key, value) VALUES ('a', 'b')")
        raise RuntimeError("boom")

    assert conn.execute("SELECT COUNT(*) FROM settings").fetchone()[0] == 0


def test_failed_migration_leaves_no_partial_schema(tmp_path, monkeypatch):
    broken = "CREATE TABLE half (id INTEGER);\nCREATE TABLE half (id INTEGER);"
    monkeypatch.setattr(migrate_module, "numbered_migrations", lambda: [(1, broken)])
    conn = connect(tmp_path / "test.db")

    with pytest.raises(sqlite3.OperationalError):
        migrate(conn)

    assert conn.execute("PRAGMA user_version").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM sqlite_master").fetchone()[0] == 0


def test_migrate_refuses_a_database_from_a_newer_release(tmp_path):
    conn = connect(tmp_path / "test.db")
    migrate(conn)
    conn.execute("PRAGMA user_version = 999")

    with pytest.raises(RuntimeError, match="newer than this Hoopshelf release"):
        migrate(conn)

    assert conn.execute("PRAGMA user_version").fetchone()[0] == 999


def test_migrate_fails_with_clear_message_without_fts5(tmp_path, monkeypatch):
    monkeypatch.setattr(migrate_module, "FTS5_PROBE", "CREATE VIRTUAL TABLE temp.p USING nope(x)")
    conn = connect(tmp_path / "test.db")

    with pytest.raises(RuntimeError, match="FTS5"):
        migrate(conn)


def test_app_startup_migrates_database(client, config):
    with client:
        pass

    conn = connect(config.data_dir / "hoopshelf.db")
    assert conn.execute("PRAGMA user_version").fetchone()[0] == NEWEST_VERSION
    conn.close()


def test_foreign_keys_stay_enforced_after_migrating(tmp_path):
    conn = connect(tmp_path / "test.db")
    migrate(conn)

    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_a_migration_that_breaks_references_is_rolled_back(tmp_path, monkeypatch):
    initial = migrate_module.numbered_migrations()[:1]
    breaking = "INSERT INTO designs (pattern_id, name) VALUES (999, 'Orphan');"
    monkeypatch.setattr(migrate_module, "numbered_migrations", lambda: [*initial, (2, breaking)])
    conn = connect(tmp_path / "test.db")

    with pytest.raises(RuntimeError, match="broken references"):
        migrate(conn)

    assert conn.execute("PRAGMA user_version").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM designs").fetchone()[0] == 0
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def migrated_to_version_1(tmp_path, monkeypatch):
    initial = migrate_module.numbered_migrations()[:1]
    with monkeypatch.context() as patch:
        patch.setattr(migrate_module, "numbered_migrations", lambda: initial)
        conn = connect(tmp_path / "test.db")
        migrate(conn)
    return conn


def fill_version_1(conn):
    with transaction(conn):
        conn.execute(
            "INSERT INTO patterns (id, title, status, folder_name, zip_name, zip_size_bytes,"
            " zip_sha256, title_suggestion, title_suggestion_source, title_suggestion_detail,"
            " cover_image_id, created_at, updated_at) VALUES (1, 'Fox', 'to_review', 'Fox (1)',"
            " 'fox.zip', 10, 'abc', 'Fox', 'zip_name', 'fox.zip', 2, 'now', 'now')"
        )
        conn.execute("INSERT INTO designs (id, pattern_id, name) VALUES (1, 1, 'Fox')")
        conn.execute(
            "INSERT INTO files (id, pattern_id, kind, name, original_path, stored_path,"
            " size_bytes, sha256) VALUES (1, 1, 'image', 'fox.jpg', 'fox.jpg', 'fox.jpg', 3, 'x')"
        )
        conn.execute(
            "INSERT INTO images (id, pattern_id, kind, design_id, version)"
            " VALUES (1, 1, 'stitch', 1, 1)"
        )
        conn.execute(
            "INSERT INTO images (id, pattern_id, kind, file_id, version)"
            " VALUES (2, 1, 'photo', 1, 3)"
        )
        for job_id, state in (("queued-job", "queued"), ("running-job", "running")):
            conn.execute(
                "INSERT INTO jobs (id, kind, state, steps, pattern_id, created_at)"
                " VALUES (?, 'ingest', ?, '[]', 1, 'now')",
                (job_id, state),
            )


def test_upgrading_from_version_1_keeps_every_row(tmp_path, monkeypatch):
    conn = migrated_to_version_1(tmp_path, monkeypatch)
    fill_version_1(conn)

    assert migrate(conn) == NEWEST_VERSION

    images = conn.execute("SELECT * FROM images ORDER BY id").fetchall()
    assert [tuple(row) for row in images] == [
        (1, 1, "stitch", None, 1, 1, 1, 0),
        (2, 1, "photo", 1, None, 3, 1, 0),
    ]
    attempts = dict(conn.execute("SELECT id, attempts FROM jobs").fetchall())
    assert attempts == {"queued-job": 0, "running-job": 1}
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_upgraded_images_keep_their_references_and_checks(tmp_path, monkeypatch):
    conn = migrated_to_version_1(tmp_path, monkeypatch)
    fill_version_1(conn)
    migrate(conn)

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO images (pattern_id, kind, design_id) VALUES (999, 'stitch', 1)")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO images (pattern_id, kind) VALUES (1, 'photo')")
    with transaction(conn):
        conn.execute("DELETE FROM patterns WHERE id = 1")
    assert conn.execute("SELECT COUNT(*) FROM images").fetchone()[0] == 0


def test_image_ids_are_not_reused_after_a_delete(tmp_path, monkeypatch):
    conn = migrated_to_version_1(tmp_path, monkeypatch)
    fill_version_1(conn)
    migrate(conn)

    with transaction(conn):
        conn.execute("DELETE FROM images WHERE id = 2")
        cursor = conn.execute(
            "INSERT INTO images (pattern_id, kind, file_id) VALUES (1, 'photo', 1)"
        )

    assert cursor.lastrowid == 3


def test_image_ids_of_a_new_database_are_not_reused_after_a_delete(conn):
    with transaction(conn):
        pattern_id = add_pattern(conn)
        design_id = add_design(conn, pattern_id)
        first = conn.execute(
            "INSERT INTO images (pattern_id, kind, design_id) VALUES (?, 'stitch', ?)",
            (pattern_id, design_id),
        ).lastrowid
        conn.execute("DELETE FROM images WHERE id = ?", (first,))
        second = conn.execute(
            "INSERT INTO images (pattern_id, kind, design_id) VALUES (?, 'stitch', ?)",
            (pattern_id, design_id),
        ).lastrowid

    assert second > first


FOREIGN_KEY_LOOKUPS = [
    ("SELECT * FROM images WHERE pattern_id = 1", "images_by_pattern"),
    ("SELECT * FROM images WHERE design_id = 1", "images_by_design"),
    ("SELECT * FROM images WHERE file_id = 1", "images_by_file"),
    ("SELECT * FROM files WHERE design_id = 1", "files_by_design"),
    ("SELECT * FROM patterns WHERE category_id = 1", "patterns_by_category"),
    ("SELECT * FROM pattern_tags WHERE tag_id = 1", "pattern_tags_by_tag"),
    ("SELECT * FROM jobs WHERE pattern_id = 1", "jobs_by_pattern"),
]


@pytest.mark.parametrize(("query", "index"), FOREIGN_KEY_LOOKUPS)
def test_rows_are_found_by_their_foreign_key_through_an_index(conn, query, index):
    plan = " ".join(row["detail"] for row in conn.execute(f"EXPLAIN QUERY PLAN {query}"))

    assert f"USING INDEX {index}" in plan or f"USING COVERING INDEX {index}" in plan


def test_upgrading_from_version_3_adds_the_indexes_and_keeps_every_row(tmp_path, monkeypatch):
    conn = migrated_to_version_1(tmp_path, monkeypatch)
    fill_version_1(conn)
    with monkeypatch.context() as patch:
        up_to_3 = migrate_module.numbered_migrations()[:3]
        patch.setattr(migrate_module, "numbered_migrations", lambda: up_to_3)
        assert migrate(conn) == 3

    assert migrate(conn) == NEWEST_VERSION

    indexes = {row["name"] for row in conn.execute("SELECT name FROM sqlite_master")}
    assert {index for _, index in FOREIGN_KEY_LOOKUPS} <= indexes
    assert conn.execute("SELECT COUNT(*) FROM images").fetchone()[0] == 2
    assert conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0] == 2


def test_upgrading_from_version_4_marks_only_designs_a_correction_left_half_done(
    tmp_path, monkeypatch
):
    conn = migrated_to_version_1(tmp_path, monkeypatch)
    fill_version_1(conn)
    with monkeypatch.context() as patch:
        up_to_4 = migrate_module.numbered_migrations()[:4]
        patch.setattr(migrate_module, "numbered_migrations", lambda: up_to_4)
        assert migrate(conn) == 4
    with transaction(conn):
        conn.execute("INSERT INTO designs (id, pattern_id, name) VALUES (2, 1, 'Unreadable')")
        conn.execute(
            "INSERT INTO designs (id, pattern_id, name, preview_source_file_id)"
            " VALUES (3, 1, 'Drawn', 1)"
        )
        conn.execute("INSERT INTO images (pattern_id, kind, design_id) VALUES (1, 'stitch', 3)")

    assert migrate(conn) == NEWEST_VERSION

    pending = dict(conn.execute("SELECT id, refresh_pending FROM designs").fetchall())
    assert pending == {1: 1, 2: 0, 3: 0}


def test_new_designs_are_not_waiting_for_a_refresh(conn):
    with transaction(conn):
        design_id = add_design(conn, add_pattern(conn))

    row = conn.execute("SELECT refresh_pending FROM designs WHERE id = ?", (design_id,))
    assert row.fetchone()[0] == 0


def test_upgraded_patterns_hand_their_zip_to_the_zip_table(tmp_path, monkeypatch):
    conn = migrated_to_version_1(tmp_path, monkeypatch)
    fill_version_1(conn)
    with transaction(conn):
        conn.execute("UPDATE sqlite_sequence SET seq = 7 WHERE name = 'patterns'")

    migrate(conn)

    [row] = conn.execute("SELECT * FROM pattern_zips").fetchall()
    assert (
        row["pattern_id"],
        row["name"],
        row["size_bytes"],
        row["sha256"],
        row["uploaded_at"],
    ) == (*(1, "fox.zip", 10, "abc", "now"),)
    assert conn.execute("SELECT DISTINCT zip_sha256 FROM files").fetchall()[0][0] == "abc"
    assert conn.execute("SELECT COUNT(*) FROM designs").fetchone()[0] == 1
    pattern = conn.execute("SELECT * FROM patterns").fetchone()
    assert (pattern["title"], pattern["cover_image_id"], pattern["kept_as_set"]) == ("Fox", 2, 0)
    with transaction(conn):
        assert add_pattern(conn) == 8


def test_upgrading_from_version_12_marks_the_zips_a_split_shared(tmp_path, monkeypatch):
    conn = migrated_to_version_1(tmp_path, monkeypatch)
    fill_version_1(conn)
    with monkeypatch.context() as patch:
        up_to_12 = migrate_module.numbered_migrations()[:12]
        patch.setattr(migrate_module, "numbered_migrations", lambda: up_to_12)
        migrate(conn)
    with transaction(conn):
        for pattern_id, checksum in ((2, "abc"), (3, "def")):
            conn.execute(
                "INSERT INTO patterns (id, title, status, folder_name, title_suggestion,"
                " title_suggestion_source, title_suggestion_detail, created_at, updated_at)"
                " VALUES (?, 'Owl', 'to_review', ?, 'Owl', 'zip_name', 'owl.zip', 'now', 'now')",
                (pattern_id, f"Owl ({pattern_id})"),
            )
            conn.execute(
                "INSERT INTO pattern_zips (pattern_id, name, size_bytes, sha256, uploaded_at)"
                " VALUES (?, ?, 10, ?, 'now')",
                (pattern_id, f"{checksum}.zip", checksum),
            )

    migrate(conn)

    partial = conn.execute(
        "SELECT sha256, is_partial FROM pattern_zips WHERE sha256 IN ('abc', 'def') ORDER BY id"
    ).fetchall()
    assert [tuple(row) for row in partial] == [("abc", 1), ("abc", 1), ("def", 0)]


def test_upgraded_patterns_keep_their_title_source_and_accept_a_folder(tmp_path, monkeypatch):
    conn = migrated_to_version_1(tmp_path, monkeypatch)
    fill_version_1(conn)
    conn.execute(
        "INSERT INTO patterns (id, title, status, folder_name, zip_name, zip_size_bytes,"
        " zip_sha256, title_suggestion, title_suggestion_source, title_suggestion_detail,"
        " created_at, updated_at) VALUES (2, 'Owl', 'to_review', 'Owl (2)', 'owl.zip', 10,"
        " 'def', 'Owl', 'pdf_heading', 'Owl', 'now', 'now')"
    )

    migrate(conn)

    sources = dict(conn.execute("SELECT id, title_suggestion_source FROM patterns").fetchall())
    assert sources == {1: "zip_name", 2: "pdf_heading"}
    conn.execute("UPDATE patterns SET title_suggestion_source = 'folder_name' WHERE id = 1")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("UPDATE patterns SET title_suggestion_source = 'guess' WHERE id = 1")


def test_upgraded_patterns_wait_to_be_sorted_again(tmp_path, monkeypatch):
    conn = migrated_to_version_1(tmp_path, monkeypatch)
    fill_version_1(conn)

    migrate(conn)

    assert list_patterns_with_outdated_sorting(conn, 1) == [1]
