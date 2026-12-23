import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from importlib import resources

from hoopshelf.db.connection import transaction

MIGRATIONS_PACKAGE = "hoopshelf.db.migrations"
FTS5_TOKENIZER = "trigram remove_diacritics 1"
FTS5_PROBE = f'CREATE VIRTUAL TABLE temp.fts5_probe USING fts5(x, tokenize = "{FTS5_TOKENIZER}")'
FTS5_MISSING_MESSAGE = (
    f'This SQLite build does not support FTS5 with the tokenizer "{FTS5_TOKENIZER}" '
    "(SQLite 3.45 or newer, compiled with FTS5). Hoopshelf needs it for search. "
    "Use the official Docker image or install a newer SQLite."
)


def require_fts5(conn: sqlite3.Connection) -> None:
    try:
        conn.execute(FTS5_PROBE)
    except sqlite3.OperationalError as error:
        raise RuntimeError(FTS5_MISSING_MESSAGE) from error
    conn.execute("DROP TABLE temp.fts5_probe")


def schema_version(conn: sqlite3.Connection) -> int:
    return conn.execute("PRAGMA user_version").fetchone()[0]


def require_known_schema(conn: sqlite3.Connection, newest_known: int) -> None:
    found = schema_version(conn)
    if found > newest_known:
        raise RuntimeError(
            f"The database schema (version {found}) is newer than this Hoopshelf release "
            f"supports (version {newest_known}). Run a newer Hoopshelf image or restore a backup."
        )


def migrate(conn: sqlite3.Connection) -> int:
    """Apply pending migrations, each in its own transaction.

    Foreign keys are off while migrations run, so a migration can rebuild a table the way
    SQLite documents for schema changes ALTER TABLE cannot make. Each migration must leave
    every reference intact before it commits.
    """
    require_fts5(conn)
    migrations = numbered_migrations()
    require_known_schema(conn, newest_known=migrations[-1][0])
    with foreign_keys_off(conn):
        for version, sql in migrations:
            with transaction(conn):
                if version <= schema_version(conn):
                    continue
                for statement in split_statements(sql):
                    conn.execute(statement)
                require_intact_references(conn, version)
                conn.execute(f"PRAGMA user_version = {version}")
    return schema_version(conn)


@contextmanager
def foreign_keys_off(conn: sqlite3.Connection) -> Iterator[None]:
    enforced = conn.execute("PRAGMA foreign_keys").fetchone()[0]
    conn.execute("PRAGMA foreign_keys = OFF")
    try:
        yield
    finally:
        if enforced:
            conn.execute("PRAGMA foreign_keys = ON")


def require_intact_references(conn: sqlite3.Connection, version: int) -> None:
    broken = conn.execute("PRAGMA foreign_key_check").fetchall()
    if broken:
        raise RuntimeError(
            f"Migration {version} left {len(broken)} broken references, "
            f"first in table {broken[0][0]}."
        )


def numbered_migrations() -> list[tuple[int, str]]:
    files = sorted(
        (f for f in resources.files(MIGRATIONS_PACKAGE).iterdir() if f.name.endswith(".sql")),
        key=lambda f: f.name,
    )
    return [(int(f.name.split("_", 1)[0]), f.read_text(encoding="utf-8")) for f in files]


def split_statements(sql: str) -> list[str]:
    statements = []
    buffer = ""
    for line in sql.splitlines(keepends=True):
        buffer += line
        if sqlite3.complete_statement(buffer):
            statements.append(buffer.strip())
            buffer = ""
    if buffer.strip():
        statements.append(buffer.strip())
    return statements
