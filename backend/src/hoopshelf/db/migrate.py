import sqlite3
from importlib import resources

from hoopshelf.db.connection import transaction

MIGRATIONS_PACKAGE = "hoopshelf.db.migrations"
FTS5_PROBE = 'CREATE VIRTUAL TABLE temp.fts5_probe USING fts5(x, tokenize = "trigram")'
FTS5_MISSING_MESSAGE = (
    "This SQLite build does not support FTS5 with the trigram tokenizer (SQLite 3.34 or newer "
    "compiled with FTS5). Hoopshelf needs it for search. Use the official Docker image or "
    "install a newer SQLite."
)


def require_fts5(conn: sqlite3.Connection) -> None:
    try:
        conn.execute(FTS5_PROBE)
    except sqlite3.OperationalError as error:
        raise RuntimeError(FTS5_MISSING_MESSAGE) from error
    conn.execute("DROP TABLE temp.fts5_probe")


def schema_version(conn: sqlite3.Connection) -> int:
    return conn.execute("PRAGMA user_version").fetchone()[0]


def migrate(conn: sqlite3.Connection) -> int:
    require_fts5(conn)
    current = schema_version(conn)
    for version, sql in pending_migrations(current):
        with transaction(conn):
            for statement in split_statements(sql):
                conn.execute(statement)
            conn.execute(f"PRAGMA user_version = {version}")
    return schema_version(conn)


def pending_migrations(current_version: int) -> list[tuple[int, str]]:
    files = sorted(
        (f for f in resources.files(MIGRATIONS_PACKAGE).iterdir() if f.name.endswith(".sql")),
        key=lambda f: f.name,
    )
    numbered = [(int(f.name.split("_", 1)[0]), f.read_text(encoding="utf-8")) for f in files]
    return [(version, sql) for version, sql in numbered if version > current_version]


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
