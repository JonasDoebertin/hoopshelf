import os
import zipfile

import pytest

from hoopshelf.ingest.export import (
    download_file_name,
    remove_leftover_archives,
    unique_archive_names,
    write_format_archive,
)
from hoopshelf.main import prepare_storage


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("Autumn Leaves Set", "Autumn-Leaves-Set_EXP.zip"),
        ("Herbstblätter – Autumn Leaves Set", "Herbstblätter-Autumn-Leaves-Set_EXP.zip"),
        ("  ", "Pattern_EXP.zip"),
        ("Fox_Baby (v2)", "Fox-Baby-v2_EXP.zip"),
        ("Herbstbla\u0308tter A\u0308pfel", "Herbstblätter-Äpfel_EXP.zip"),
    ],
)
def test_download_file_name(title, expected):
    assert download_file_name(title, "EXP") == expected


def test_equal_names_get_a_counter_before_the_extension():
    assert unique_archive_names(["A.exp", "B.exp", "A.exp", "A.exp"]) == [
        "A.exp",
        "B.exp",
        "A (2).exp",
        "A (3).exp",
    ]


def test_names_are_compared_without_regard_to_case():
    assert unique_archive_names(["A.exp", "a.EXP"]) == ["A.exp", "a (2).EXP"]


def test_counter_skips_names_that_are_taken():
    assert unique_archive_names(["A.exp", "A (2).exp", "A.exp"]) == [
        "A.exp",
        "A (2).exp",
        "A (3).exp",
    ]


def test_archive_holds_the_files_flat_under_their_names(tmp_path):
    source = tmp_path / "stored" / "x.exp"
    source.parent.mkdir()
    source.write_bytes(b"stitches")
    target = tmp_path / "out.zip"

    count = write_format_archive([("Blätter.exp", source)], target)

    assert count == 1
    with zipfile.ZipFile(target) as archive:
        info = archive.getinfo("Blätter.exp")
        assert archive.read("Blätter.exp") == b"stitches"
        assert info.compress_type == zipfile.ZIP_DEFLATED
        assert info.flag_bits & 0x800


def test_file_dated_before_1980_is_written_with_the_earliest_zip_date(tmp_path):
    source = tmp_path / "old.exp"
    source.write_bytes(b"stitches")
    os.utime(source, (0, 0))
    target = tmp_path / "out.zip"

    write_format_archive([("old.exp", source)], target)

    with zipfile.ZipFile(target) as archive:
        assert archive.read("old.exp") == b"stitches"
        assert archive.getinfo("old.exp").date_time == (1980, 1, 1, 0, 0, 0)


def test_leftover_archives_are_removed(paths):
    (paths.outgoing_dir / "old.zip").write_bytes(b"x")

    remove_leftover_archives(paths)

    assert list(paths.outgoing_dir.iterdir()) == []


def test_startup_removes_leftover_archives(paths):
    (paths.outgoing_dir / "old.zip").write_bytes(b"x")

    prepare_storage(paths)

    assert list(paths.outgoing_dir.iterdir()) == []
