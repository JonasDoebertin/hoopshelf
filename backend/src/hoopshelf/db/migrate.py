import sqlite3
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
    require_fts5(conn)
    migrations = numbered_migrations()
    require_known_schema(conn, newest_known=migrations[-1][0])
    for version, sql in migrations:
        with transaction(conn):
            if version <= schema_version(conn):
                continue
            for statement in split_statements(sql):
                conn.execute(statement)
            conn.execute(f"PRAGMA user_version = {version}")
    return schema_version(conn)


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
