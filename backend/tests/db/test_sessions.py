import hashlib
from datetime import UTC, datetime, timedelta

from hoopshelf.db.connection import connect, transaction
from hoopshelf.db.sessions import (
    SessionUse,
    create_session,
    delete_expired_sessions,
    delete_other_sessions,
    touch_session,
    use_session,
)

START = datetime(2027, 1, 1, tzinfo=UTC)


def new_session(conn, now=START):
    with transaction(conn):
        return create_session(conn, now)


def touch(conn, token, now):
    with transaction(conn):
        return touch_session(conn, token, now)


def session_rows(conn):
    return conn.execute("SELECT * FROM sessions ORDER BY created_at").fetchall()


def test_token_is_stored_only_as_its_hash(conn):
    token = new_session(conn)

    [row] = session_rows(conn)
    assert row["token_hash"] == hashlib.sha256(token.encode()).hexdigest()
    assert token not in tuple(row)


def test_tokens_differ(conn):
    assert new_session(conn) != new_session(conn)


def test_new_session_is_valid(conn):
    assert touch(conn, new_session(conn), START)


def test_unknown_token_is_not_valid(conn):
    new_session(conn)

    assert not touch(conn, "unknown", START)


def test_session_ends_after_a_year_without_use(conn):
    token = new_session(conn)

    assert touch(conn, token, START + timedelta(days=364))
    assert not touch(conn, new_session(conn), START + timedelta(days=366))


def test_use_keeps_the_session_alive(conn):
    token = new_session(conn)

    assert touch(conn, token, START + timedelta(days=300))
    assert touch(conn, token, START + timedelta(days=600))


def test_use_is_written_at_most_once_an_hour(conn):
    token = new_session(conn)

    touch(conn, token, START + timedelta(minutes=59))
    [row] = session_rows(conn)
    assert datetime.fromisoformat(row["last_seen_at"]) == START

    touch(conn, token, START + timedelta(hours=1))
    [row] = session_rows(conn)
    assert datetime.fromisoformat(row["last_seen_at"]) == START + timedelta(hours=1)
    assert datetime.fromisoformat(row["expires_at"]) == START + timedelta(hours=1, days=365)


def test_other_sessions_end(conn):
    kept = new_session(conn)
    other = new_session(conn)

    with transaction(conn):
        delete_other_sessions(conn, kept)

    assert touch(conn, kept, START)
    assert not touch(conn, other, START)


def test_all_sessions_end_without_a_session_to_keep(conn):
    new_session(conn)
    new_session(conn)

    with transaction(conn):
        delete_other_sessions(conn, None)

    assert session_rows(conn) == []


def test_expired_sessions_are_deleted(conn):
    new_session(conn, START)
    fresh = new_session(conn, START + timedelta(days=200))

    with transaction(conn):
        delete_expired_sessions(conn, START + timedelta(days=366))

    [row] = session_rows(conn)
    assert row["token_hash"] == hashlib.sha256(fresh.encode()).hexdigest()


def use(conn, token, now):
    with transaction(conn):
        return use_session(conn, token, now)


def test_use_tells_when_the_session_was_refreshed(conn):
    token = new_session(conn)

    assert use(conn, token, START + timedelta(minutes=59)) is SessionUse.VALID
    assert use(conn, token, START + timedelta(hours=1)) is SessionUse.REFRESHED
    assert use(conn, token, START + timedelta(hours=1, minutes=1)) is SessionUse.VALID
    assert use(conn, "unknown", START) is SessionUse.INVALID


def test_refresh_blocked_by_another_writer_keeps_the_session_valid(conn, tmp_path):
    token = new_session(conn)
    conn.execute("PRAGMA busy_timeout = 0")
    writer = connect(tmp_path / "test.db")
    try:
        writer.execute("BEGIN IMMEDIATE")

        assert use_session(conn, token, START + timedelta(hours=2)) is SessionUse.VALID

        writer.execute("ROLLBACK")
    finally:
        writer.close()
    [row] = session_rows(conn)
    assert datetime.fromisoformat(row["last_seen_at"]) == START
