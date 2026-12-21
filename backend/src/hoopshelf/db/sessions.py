import hashlib
import secrets
import sqlite3
from datetime import UTC, datetime, timedelta
from enum import Enum, auto

SESSION_LIFETIME = timedelta(days=365)
TOUCH_INTERVAL = timedelta(hours=1)
TOKEN_BYTES = 32


class SessionUse(Enum):
    INVALID = auto()
    VALID = auto()
    REFRESHED = auto()


def create_session(conn: sqlite3.Connection, now: datetime) -> str:
    token = secrets.token_urlsafe(TOKEN_BYTES)
    conn.execute(
        "INSERT INTO sessions (token_hash, created_at, last_seen_at, expires_at)"
        " VALUES (?, ?, ?, ?)",
        (_token_hash(token), _timestamp(now), _timestamp(now), _timestamp(now + SESSION_LIFETIME)),
    )
    return token


def touch_session(conn: sqlite3.Connection, token: str, now: datetime) -> bool:
    """Whether the token belongs to an unexpired session; use moves its end a year ahead."""
    return use_session(conn, token, now) is not SessionUse.INVALID


def use_session(conn: sqlite3.Connection, token: str, now: datetime) -> SessionUse:
    """Checks the token and, at most once an hour, moves the end of its session a year ahead.

    A refresh that cannot get the write lock is skipped; the session stays valid and the
    next request tries again."""
    token_hash = _token_hash(token)
    row = conn.execute(
        "SELECT last_seen_at, expires_at FROM sessions WHERE token_hash = ?", (token_hash,)
    ).fetchone()
    if row is None or datetime.fromisoformat(row["expires_at"]) <= now:
        return SessionUse.INVALID
    if now - datetime.fromisoformat(row["last_seen_at"]) < TOUCH_INTERVAL:
        return SessionUse.VALID
    try:
        conn.execute(
            "UPDATE sessions SET last_seen_at = ?, expires_at = ? WHERE token_hash = ?",
            (_timestamp(now), _timestamp(now + SESSION_LIFETIME), token_hash),
        )
    except sqlite3.OperationalError as error:
        if not _is_lock_error(error):
            raise
        return SessionUse.VALID
    return SessionUse.REFRESHED


def delete_other_sessions(conn: sqlite3.Connection, keep_token: str | None) -> None:
    if keep_token is None:
        conn.execute("DELETE FROM sessions")
    else:
        conn.execute("DELETE FROM sessions WHERE token_hash != ?", (_token_hash(keep_token),))


def delete_expired_sessions(conn: sqlite3.Connection, now: datetime) -> None:
    conn.execute("DELETE FROM sessions WHERE expires_at <= ?", (_timestamp(now),))


def _is_lock_error(error: sqlite3.OperationalError) -> bool:
    primary_code = error.sqlite_errorcode & 0xFF
    return primary_code in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED)


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8", "surrogatepass")).hexdigest()


def _timestamp(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat(timespec="microseconds")
