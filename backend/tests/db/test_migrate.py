import sqlite3

import pytest

from hoopshelf.db import migrate as migrate_module
from hoopshelf.db.connection import connect, transaction
from hoopshelf.db.migrate import migrate

EXPECTED_TABLES = {
    "settings",
    "sessions",
    "categories",
    "tags",
    "patterns",
    "pattern_tags",
    "designs",
    "files",
    "images",
    "jobs",
    "pattern_search",
}


def test_migrate_applies_initial_schema_and_is_idempotent(tmp_path):
    conn = connect(tmp_path / "test.db")
    assert migrate(conn) == 1
    assert migrate(conn) == 1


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
    assert conn.execute("PRAGMA user_version").fetchone()[0] == 1
    conn.close()
