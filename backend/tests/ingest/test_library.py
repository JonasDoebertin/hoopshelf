import hashlib
import os
import stat

import pytest

from hoopshelf.db.connection import transaction
from hoopshelf.ingest.library import (
    delete_pattern_folder,
    finalize_pattern_folder,
    is_plain_component,
    pattern_folder_name,
    reconcile_folders,
    rename_pattern_folder,
    staged_job_ids,
)
from hoopshelf.paths import Paths


@pytest.fixture
def paths(config):
    paths = Paths(config)
    paths.ensure_directories()
    return paths


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("Autumn Leaves Set", "Autumn Leaves Set (12)"),
        ('A/B: "C"?', "A B C (12)"),
        ("Tree. ", "Tree (12)"),
        ("...", "Pattern (12)"),
        ("", "Pattern (12)"),
        ("x" * 200, "x" * 80 + " (12)"),
        ("a  \t b\nc", "a b c (12)"),
        ("a\x00b\x1fc", "a b c (12)"),
        (".hidden", "hidden (12)"),
        (" . .hidden", "hidden (12)"),
        ("x" * 79 + ". tail", "x" * 79 + " (12)"),
        ("x" * 78 + " . tail", "x" * 78 + " (12)"),
    ],
)
def test_pattern_folder_name(title, expected):
    assert pattern_folder_name(title, 12) == expected


def test_pattern_folder_name_fits_the_byte_limit_of_a_name():
    name = pattern_folder_name("語" * 80, 12)

    assert name == "語" * 65 + " (12)"
    assert is_plain_component(name)


def stage_upload(paths, job_id="job1", zip_bytes=b"zip content"):
    paths.incoming_zip(job_id).write_bytes(zip_bytes)
    unpacked = paths.incoming_unpack_dir(job_id)
    (unpacked / "sub").mkdir(parents=True)
    (unpacked / "sub" / "a.pes").write_bytes(b"pes")
    return hashlib.sha256(zip_bytes).hexdigest()


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_finalize_moves_zip_read_only_and_files_into_the_pattern_folder(paths):
    digest = stage_upload(paths)

    finalize_pattern_folder(paths, "job1", "Set (1)", "set.zip")

    original = paths.pattern_original_dir("Set (1)") / "set.zip"
    assert sha256(original) == digest
    assert stat.S_IMODE(original.stat().st_mode) == 0o444
    assert (paths.pattern_files_dir("Set (1)") / "sub" / "a.pes").read_bytes() == b"pes"
    assert not paths.incoming_zip("job1").exists()
    assert not paths.incoming_unpack_dir("job1").exists()


def test_finalize_twice_changes_nothing(paths):
    digest = stage_upload(paths)
    finalize_pattern_folder(paths, "job1", "Set (1)", "set.zip")

    finalize_pattern_folder(paths, "job1", "Set (1)", "set.zip")

    original = paths.pattern_original_dir("Set (1)") / "set.zip"
    assert sha256(original) == digest
    assert stat.S_IMODE(original.stat().st_mode) == 0o444
    assert (paths.pattern_files_dir("Set (1)") / "sub" / "a.pes").exists()


def test_finalize_completes_a_run_interrupted_after_the_first_move(paths):
    digest = stage_upload(paths)
    original = paths.pattern_original_dir("Set (1)") / "set.zip"
    original.parent.mkdir(parents=True)
    os.replace(paths.incoming_zip("job1"), original)

    finalize_pattern_folder(paths, "job1", "Set (1)", "set.zip")

    assert sha256(original) == digest
    assert stat.S_IMODE(original.stat().st_mode) == 0o444
    assert (paths.pattern_files_dir("Set (1)") / "sub" / "a.pes").exists()


def test_rename_moves_the_folder(paths):
    paths.pattern_dir("Old (1)").mkdir()

    rename_pattern_folder(paths, "Old (1)", "New (1)")

    assert paths.pattern_dir("New (1)").is_dir()
    assert not paths.pattern_dir("Old (1)").exists()


def test_rename_can_change_only_the_case(paths):
    paths.pattern_dir("Old (1)").mkdir()

    rename_pattern_folder(paths, "Old (1)", "OLD (1)")

    assert [entry.name for entry in paths.library_dir.iterdir() if entry.name.endswith(")")] == [
        "OLD (1)"
    ]


def test_rename_to_an_existing_name_raises(paths):
    paths.pattern_dir("Old (1)").mkdir()
    paths.pattern_dir("New (1)").mkdir()

    with pytest.raises(FileExistsError):
        rename_pattern_folder(paths, "Old (1)", "New (1)")
    assert paths.pattern_dir("Old (1)").is_dir()


def test_delete_removes_the_library_folder_and_the_previews(paths):
    stage_upload(paths)
    finalize_pattern_folder(paths, "job1", "Set (7)", "set.zip")
    paths.pattern_previews_dir(7).mkdir(parents=True)
    (paths.pattern_previews_dir(7) / "image-1-thumb.webp").write_bytes(b"x")

    delete_pattern_folder(paths, "Set (7)", 7)

    assert not paths.pattern_dir("Set (7)").exists()
    assert not paths.pattern_previews_dir(7).exists()


def test_delete_skips_what_is_missing(paths):
    delete_pattern_folder(paths, "Gone (7)", 7)


UNSAFE_NAMES = [
    "",
    ".",
    "..",
    "../x",
    "/abs",
    "a/b",
    "a\\b",
    ".hoopshelf",
    ".hoopshelf/incoming",
    "a\x00b",
    "a" * 197 + ".zip",
    "ä" * 101,
]


def test_names_up_to_the_byte_limit_are_plain():
    assert is_plain_component("a" * 196 + ".zip")
    assert is_plain_component("ä" * 100)


@pytest.mark.parametrize("folder_name", UNSAFE_NAMES)
def test_delete_refuses_names_that_are_not_a_single_component(paths, folder_name):
    with pytest.raises(ValueError, match="plain name"):
        delete_pattern_folder(paths, folder_name, 7)


@pytest.mark.parametrize("name", UNSAFE_NAMES)
def test_finalize_refuses_unsafe_names(paths, name):
    stage_upload(paths)

    with pytest.raises(ValueError, match="plain name"):
        finalize_pattern_folder(paths, "job1", name, "set.zip")
    with pytest.raises(ValueError, match="plain name"):
        finalize_pattern_folder(paths, "job1", "Set (1)", name)
    assert paths.incoming_zip("job1").exists()


@pytest.mark.parametrize("name", UNSAFE_NAMES)
def test_rename_refuses_unsafe_names(paths, name):
    paths.pattern_dir("Old (1)").mkdir()

    with pytest.raises(ValueError, match="plain name"):
        rename_pattern_folder(paths, "Old (1)", name)
    with pytest.raises(ValueError, match="plain name"):
        rename_pattern_folder(paths, name, "New (1)")
    assert paths.pattern_dir("Old (1)").is_dir()


def test_finalize_never_overwrites_an_existing_zip(paths):
    stage_upload(paths, zip_bytes=b"staged")
    original = paths.pattern_original_dir("Set (1)") / "set.zip"
    original.parent.mkdir(parents=True)
    original.write_bytes(b"existing")

    with pytest.raises(FileExistsError):
        finalize_pattern_folder(paths, "job1", "Set (1)", "set.zip")

    assert original.read_bytes() == b"existing"
    assert paths.incoming_zip("job1").read_bytes() == b"staged"


def test_finalize_after_both_moves_only_fixes_the_mode(paths):
    digest = stage_upload(paths)
    finalize_pattern_folder(paths, "job1", "Set (1)", "set.zip")
    original = paths.pattern_original_dir("Set (1)") / "set.zip"
    original.chmod(0o644)

    finalize_pattern_folder(paths, "job1", "Set (1)", "set.zip")

    assert stat.S_IMODE(original.stat().st_mode) == 0o444
    assert sha256(original) == digest


def insert_pattern(conn, folder_name):
    cursor = conn.execute(
        "INSERT INTO patterns (title, status, folder_name, zip_name, zip_size_bytes, zip_sha256,"
        " title_suggestion, title_suggestion_source, title_suggestion_detail, created_at, updated_at)"
        " VALUES ('t', 'saved', ?, 'a.zip', 1, ?, 't', 'zip_name', 'a.zip', 'now', 'now')",
        (folder_name, folder_name),
    )
    return cursor.lastrowid


def insert_job(conn, job_id, state, pattern_id=None):
    conn.execute(
        "INSERT INTO jobs (id, kind, state, steps, pattern_id, created_at)"
        " VALUES (?, 'ingest', ?, '[]', ?, 'now')",
        (job_id, state, pattern_id),
    )


def folder_name_of(conn, pattern_id):
    return conn.execute("SELECT folder_name FROM patterns WHERE id = ?", (pattern_id,)).fetchone()[
        0
    ]


def test_reconcile_repairs_a_row_whose_folder_was_renamed_on_disk(paths, conn):
    with transaction(conn):
        pattern_id = insert_pattern(conn, "Old (1)")
    paths.pattern_dir(f"New title ({pattern_id})").mkdir()

    with transaction(conn):
        reconcile_folders(paths, conn)

    assert folder_name_of(conn, pattern_id) == f"New title ({pattern_id})"


def test_reconcile_leaves_a_row_whose_folder_exists(paths, conn):
    with transaction(conn):
        pattern_id = insert_pattern(conn, "Set (1)")
    paths.pattern_dir("Set (1)").mkdir()
    paths.pattern_dir("Other (1)").mkdir()

    reconcile_folders(paths, conn)

    assert folder_name_of(conn, pattern_id) == "Set (1)"


@pytest.mark.parametrize("candidates", [[], ["A (1)", "B (1)"]])
def test_reconcile_leaves_a_row_without_exactly_one_candidate_and_warns(
    paths, conn, caplog, candidates
):
    with transaction(conn):
        pattern_id = insert_pattern(conn, "Old (1)")
    for name in candidates:
        paths.pattern_dir(name.replace("1", str(pattern_id))).mkdir()

    reconcile_folders(paths, conn)

    assert folder_name_of(conn, pattern_id) == "Old (1)"
    assert "Old (1)" in caplog.text


def test_reconcile_clears_staging_that_belongs_to_no_active_job(paths, conn):
    with transaction(conn):
        insert_job(conn, "queued1", "queued")
        insert_job(conn, "running1", "running")
        insert_job(conn, "done1", "done")
    paths.incoming_part("abc").write_bytes(b"partial")
    for kept in ("queued1", "running1"):
        paths.incoming_zip(kept).write_bytes(b"zip")
        paths.incoming_unpack_dir(kept).mkdir()
        paths.incoming_part(kept).write_bytes(b"part")
    paths.incoming_zip("done1").write_bytes(b"zip")
    paths.incoming_unpack_dir("done1").mkdir()
    (paths.incoming_unpack_dir("done1") / "f").write_bytes(b"f")

    reconcile_folders(paths, conn)

    assert sorted(entry.name for entry in paths.incoming_dir.iterdir()) == [
        "queued1",
        "queued1.zip",
        "queued1.zip.part",
        "running1",
        "running1.zip",
        "running1.zip.part",
    ]


@pytest.mark.parametrize("state", ["failed", "done", "running"])
def test_reconcile_moves_staging_a_pattern_refers_to_into_its_folder(paths, conn, state):
    digest = stage_upload(paths)
    with transaction(conn):
        pattern_id = insert_pattern(conn, "Set (1)")
        insert_job(conn, "job1", state, pattern_id)

    reconcile_folders(paths, conn)

    assert sha256(paths.pattern_original_dir("Set (1)") / "a.zip") == digest
    assert (paths.pattern_files_dir("Set (1)") / "sub" / "a.pes").read_bytes() == b"pes"
    assert list(paths.incoming_dir.iterdir()) == []


def test_reconcile_keeps_staging_it_cannot_move_and_warns(paths, conn, caplog):
    digest = stage_upload(paths)
    with transaction(conn):
        pattern_id = insert_pattern(conn, "Set (1)")
        insert_job(conn, "job1", "failed", pattern_id)
    blocking = paths.pattern_original_dir("Set (1)") / "a.zip"
    blocking.parent.mkdir(parents=True)
    blocking.write_bytes(b"something else")

    reconcile_folders(paths, conn)

    assert sha256(paths.incoming_zip("job1")) == digest
    assert paths.incoming_unpack_dir("job1").is_dir()
    assert "job1" in caplog.text


def test_staged_job_ids_name_jobs_with_a_staged_zip_or_unpacked_files(paths):
    paths.incoming_zip("zipped").write_bytes(b"zip")
    paths.incoming_unpack_dir("unpacked").mkdir()
    paths.incoming_part("uploading").write_bytes(b"part")

    assert staged_job_ids(paths) == {"zipped", "unpacked"}


def make_pattern_folder(paths, folder_name, entries=("original", "files")):
    for entry in entries:
        (paths.pattern_dir(folder_name) / entry).mkdir(parents=True)


def deleted_pattern_id(conn):
    with transaction(conn):
        pattern_id = insert_pattern(conn, "Deleted (0)")
        conn.execute("DELETE FROM patterns WHERE id = ?", (pattern_id,))
    return pattern_id


def test_reconcile_removes_previews_of_patterns_that_no_longer_exist(paths, conn):
    with transaction(conn):
        kept = insert_pattern(conn, "Set (1)")
    for name in (str(kept), str(kept + 1), "notes"):
        (paths.previews_dir / name).mkdir()
        (paths.previews_dir / name / "image-1-thumb.webp").write_bytes(b"x")

    reconcile_folders(paths, conn)

    assert sorted(entry.name for entry in paths.previews_dir.iterdir()) == sorted(
        [str(kept), "notes"]
    )


def test_reconcile_removes_the_folder_of_a_deleted_pattern(paths, conn):
    pattern_id = deleted_pattern_id(conn)
    make_pattern_folder(paths, f"Deleted ({pattern_id})")

    reconcile_folders(paths, conn)

    assert not paths.pattern_dir(f"Deleted ({pattern_id})").exists()


@pytest.mark.parametrize(
    ("make_folder", "reason"),
    [
        (lambda paths, pid: make_pattern_folder(paths, f"Kept ({pid})"), "row exists"),
        (lambda paths, pid: make_pattern_folder(paths, f"Kept ({pid + 1})"), "id never used"),
        (lambda paths, pid: make_pattern_folder(paths, "Kept"), "no id suffix"),
        (lambda paths, pid: make_pattern_folder(paths, f".Kept ({pid - 1})"), "hidden"),
        (
            lambda paths, pid: make_pattern_folder(
                paths, f"Kept ({pid - 1})", ("original", "files", "mine")
            ),
            "foreign content",
        ),
    ],
)
def test_reconcile_keeps_folders_it_cannot_prove_orphaned(paths, conn, make_folder, reason):
    deleted_pattern_id(conn)
    with transaction(conn):
        pattern_id = insert_pattern(conn, "Kept (0)")
    make_folder(paths, pattern_id)
    before = sorted(entry.name for entry in paths.library_dir.iterdir())

    reconcile_folders(paths, conn)

    assert sorted(entry.name for entry in paths.library_dir.iterdir()) == before, reason
