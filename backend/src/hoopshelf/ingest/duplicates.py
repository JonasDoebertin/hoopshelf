import sqlite3
from dataclasses import dataclass


@dataclass(frozen=True)
class MatchingFile:
    file_id: int
    design_id: int | None
    other_pattern_id: int


def find_pattern_by_zip_sha256(conn: sqlite3.Connection, zip_sha256: str) -> int | None:
    row = conn.execute("SELECT id FROM patterns WHERE zip_sha256 = ?", (zip_sha256,)).fetchone()
    return None if row is None else row["id"]


def find_matching_files(conn: sqlite3.Connection, pattern_id: int) -> list[MatchingFile]:
    """Embroidery files of the pattern that equal a file of another pattern, once per pattern."""
    rows = conn.execute(
        "SELECT DISTINCT own.id AS file_id, own.design_id, other.pattern_id AS other_pattern_id"
        " FROM files AS own"
        " JOIN files AS other"
        "   ON other.sha256 = own.sha256 AND other.pattern_id <> own.pattern_id"
        " WHERE own.pattern_id = ? AND own.kind = 'embroidery'"
        " ORDER BY own.id, other.pattern_id",
        (pattern_id,),
    ).fetchall()
    return [MatchingFile(row["file_id"], row["design_id"], row["other_pattern_id"]) for row in rows]
