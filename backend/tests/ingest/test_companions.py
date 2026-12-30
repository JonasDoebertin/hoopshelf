import sqlite3

import pytest

from hoopshelf.ingest.companions import DesignsByFileName, companions_by_exp, design_of_companion

SCHEMA = "CREATE TABLE files (id, design_id, kind, format, name, original_path, zip_sha256)"


def design_for(companion, exp_files):
    return design_of_companion(DesignsByFileName(exp_files.items()), companion)


@pytest.mark.parametrize("extension", ["inf", "bmp", "INF", "BMP"])
def test_a_companion_joins_the_exp_next_to_it(extension):
    exp_files = {"4x4/Fox.exp": 1, "5x7/Fox.exp": 2, "4x4/Owl.exp": 3}
    assert design_for(f"5x7/fox.{extension}", exp_files) == 2


def test_an_inf_is_found_across_one_folder_per_format_but_a_bmp_may_be_a_photo():
    assert design_for("INF/Fox.inf", {"EXP/Fox.exp": 1}) == 1
    assert design_for("BMP/Fox.bmp", {"EXP/Fox.exp": 1}) is None


def test_an_inf_with_several_possible_designs_stays_where_it_is():
    assert design_for("INF/Fox.inf", {"4x4/Fox.exp": 1, "5x7/Fox.exp": 2}) is None


@pytest.mark.parametrize("name", ["Owl.inf", "Fox.dgt", "Fox.jpg", "Fox"])
def test_other_files_have_no_design(name):
    assert design_for(name, {"Fox.exp": 1}) is None


def test_names_are_compared_in_one_unicode_form():
    assert design_for("Fu\u0308chse.inf", {"F\u00fcchse.exp": 1}) == 1


def pairs(*files):
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute(SCHEMA)
    for file_id, (path, design_id, checksum) in enumerate(files, start=1):
        extension = path.rsplit(".", 1)[-1].upper()
        kind = "other" if extension in ("INF", "BMP", "TXT") else "embroidery"
        conn.execute(
            "INSERT INTO files VALUES (?, ?, ?, ?, ?, ?, ?)",
            (file_id, design_id, kind, extension, path.rsplit("/", 1)[-1], path, checksum),
        )
    rows = conn.execute("SELECT * FROM files ORDER BY id").fetchall()
    return {
        exp_id: [row["id"] for row in companions]
        for exp_id, companions in companions_by_exp(rows).items()
    }


def test_two_exp_files_of_a_design_keep_their_own_companions():
    assert pairs(
        ("A/Fox.exp", 1, "z"), ("B/Fox.exp", 1, "z"), ("A/Fox.inf", 1, "z"), ("B/Fox.bmp", 1, "z")
    ) == {1: [3], 2: [4]}


def test_a_companion_moved_into_a_design_belongs_to_its_only_exp():
    assert pairs(("Fox.exp", 1, "z"), ("Owl.inf", 1, "y"), ("Fox.txt", 1, "z")) == {1: [2]}
    assert pairs(("Fox.exp", 1, "z"), ("Elk.exp", 1, "z"), ("Owl.inf", 1, "z")) == {}


def test_an_exp_has_one_companion_of_each_kind_and_the_same_name_wins():
    assert pairs(
        ("Fox.exp", 1, "z"), ("Elk.inf", 1, "z"), ("Fox.bmp", 1, "z"), ("Fox.inf", 1, "z")
    ) == {1: [4, 3]}


def test_files_without_a_design_pair_only_by_name_within_their_zip():
    assert pairs(
        ("Fox.exp", None, "z"),
        ("Fox.inf", None, "z"),
        ("Owl.inf", None, "z"),
        ("Fox.bmp", None, "y"),
    ) == {1: [2]}


def test_pairs_never_cross_designs():
    assert pairs(("Fox.exp", 1, "z"), ("Fox.inf", 2, "z"), ("Fox.bmp", None, "z")) == {}
