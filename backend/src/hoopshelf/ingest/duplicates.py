import sqlite3
from dataclasses import dataclass


@dataclass(frozen=True)
class MatchingFile:
    file_id: int
    design_id: int | None
    other_pattern_id: int


@dataclass(frozen=True)
class KnownZip:
    uploaded_at: str
    pattern_ids: tuple[int, ...]


def find_known_zip(conn: sqlite3.Connection, zip_sha256: str) -> KnownZip | None:
    """The patterns that hold designs of this ZIP; a split leaves several of them."""
    rows = conn.execute(
        "SELECT pattern_id, uploaded_at FROM pattern_zips WHERE sha256 = ? ORDER BY pattern_id DESC",
        (zip_sha256,),
    ).fetchall()
    if not rows:
        return None
    return KnownZip(
        uploaded_at=min(row["uploaded_at"] for row in rows),
        pattern_ids=tuple(row["pattern_id"] for row in rows),
    )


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
