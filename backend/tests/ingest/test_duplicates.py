from hoopshelf.db.connection import transaction
from hoopshelf.ingest.duplicates import (
    KnownZip,
    MatchingFile,
    find_known_zip,
    find_matching_files,
)
from tests.builders.rows import add_design, add_file, add_pattern


def test_patterns_are_found_by_the_checksum_of_their_zip(conn):
    with transaction(conn):
        first = add_pattern(conn, zip_sha256="abc")
        second = add_pattern(conn, zip_sha256="abc")
        add_pattern(conn, zip_sha256="other")
        for pattern_id, uploaded_at in ((first, "2026-12-02"), (second, "2026-12-01")):
            conn.execute(
                "UPDATE pattern_zips SET uploaded_at = ? WHERE pattern_id = ?",
                (uploaded_at, pattern_id),
            )

    assert find_known_zip(conn, "abc") == KnownZip("2026-12-01", (second, first))
    assert find_known_zip(conn, "def") is None


def test_embroidery_files_equal_to_files_of_other_patterns_match(conn):
    with transaction(conn):
        earlier = add_pattern(conn)
        later = add_pattern(conn)
        add_file(conn, earlier, "leaf.pes", sha256="leaf")
        add_file(conn, earlier, "copy/leaf.pes", sha256="leaf")
        design_id = add_design(conn, later, "leaf")
        leaf_id = add_file(conn, later, "leaf.pes", design_id=design_id, sha256="leaf")
        add_file(conn, later, "own.pes", sha256="own")

    assert find_matching_files(conn, later) == [MatchingFile(leaf_id, design_id, earlier)]
    assert {match.other_pattern_id for match in find_matching_files(conn, earlier)} == {later}


def test_only_embroidery_files_of_the_pattern_are_compared(conn):
    with transaction(conn):
        earlier = add_pattern(conn)
        later = add_pattern(conn)
        add_file(conn, earlier, "a.pdf", kind="instruction", sha256="same")
        add_file(conn, later, "a.pdf", kind="instruction", sha256="same")

    assert find_matching_files(conn, later) == []


def test_files_within_the_same_pattern_do_not_match(conn):
    with transaction(conn):
        pattern_id = add_pattern(conn)
        add_file(conn, pattern_id, "a/leaf.pes", sha256="leaf")
        add_file(conn, pattern_id, "b/leaf.pes", sha256="leaf")

    assert find_matching_files(conn, pattern_id) == []


def test_each_other_pattern_is_listed_once_per_file(conn):
    with transaction(conn):
        first = add_pattern(conn)
        second = add_pattern(conn)
        later = add_pattern(conn)
        for other in (first, second):
            add_file(conn, other, "leaf.pes", sha256="leaf")
            add_file(conn, other, "leaf copy.pes", sha256="leaf")
        leaf_id = add_file(conn, later, "leaf.pes", sha256="leaf")

    assert find_matching_files(conn, later) == [
        MatchingFile(leaf_id, None, first),
        MatchingFile(leaf_id, None, second),
    ]


def test_matching_looks_files_up_by_checksum(conn):
    statements = []
    conn.set_trace_callback(statements.append)
    find_matching_files(conn, 1)
    conn.set_trace_callback(None)

    (query,) = statements
    plan = conn.execute(f"EXPLAIN QUERY PLAN {query}").fetchall()
    assert any("files_by_sha256" in row["detail"] for row in plan)
