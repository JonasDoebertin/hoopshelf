import itertools
from pathlib import PurePosixPath

import pytest

from hoopshelf.ingest.grouping import EmbroideryFile, group_designs


def file(path: str, original_path: str | None = None) -> EmbroideryFile:
    stored = PurePosixPath(path)
    return EmbroideryFile(stored, stored.suffix.removeprefix(".").upper(), original_path or path)


def names(paths):
    return [group.name for group in group_designs([file(path) for path in paths])]


def sizes(paths):
    return [len(group.files) for group in group_designs([file(path) for path in paths])]


def test_same_name_different_formats_is_one_design():
    assert names(["A.exp", "A.pes", "A.jef"]) == ["A"]


def test_case_and_spaces_do_not_split_a_design():
    assert sizes(["Leaf.PES", "leaf.exp", "Leaf .jef"]) == [3]


def test_format_folders_do_not_split_a_design():
    assert sizes(["PES/A.pes", "EXP/A.exp", "Set_JEF/a.JEF", "Set DST/A.dst"]) == [4]


def test_brand_folders_do_not_split_a_design():
    assert sizes(["Brother PES/A.pes", "Janome JEF/A.jef"]) == [2]


def test_a_doubled_format_that_folders_do_not_explain_stays_in_one_design():
    assert sizes(["PES/A.pes", "EXP/A.pes", "EXP/A.exp"]) == [3]


def test_size_folders_split_and_names_say_which():
    paths = ["10x10/leaf.pes", "10x10/leaf.exp", "13x18/leaf.pes", "13x18/leaf.exp"]
    assert names(paths) == ["leaf (10x10)", "leaf (13x18)"]


def test_a_misnamed_file_becomes_its_own_design():
    paths = ["Schul_ABC_O.exp", "Schul_ABC_O.vp3", "ABC_O.pes"]
    assert names(paths) == ["ABC_O", "Schul_ABC_O"]


def test_composed_and_decomposed_names_are_one_design():
    assert sizes(["Bl\u00e4tter.pes", "Bla\u0308tter.exp"]) == [2]


def test_designs_come_in_natural_order():
    assert names(["A10.pes", "a2.pes", "A1.pes"]) == ["A1", "a2", "A10"]


def test_the_most_frequent_spelling_names_the_design():
    assert names(["LEAF.pes", "Leaf.exp", "Leaf.jef"]) == ["Leaf"]


def test_collided_stored_names_still_form_one_design_with_a_doubled_format():
    files = [
        file("A.pes", "A.pes"),
        file("a (2).PES", "a.PES"),
        file("A.exp", "A.exp"),
    ]
    groups = group_designs(files)
    assert [(group.name, len(group.files)) for group in groups] == [("A", 3)]
    assert [f.format for f in groups[0].files].count("PES") == 2


def designs_and_sizes(paths):
    return [(group.name, len(group.files)) for group in group_designs([file(p) for p in paths])]


def test_size_folders_above_brand_folders_split_by_size_only():
    paths = [
        "4x4/Brother/leaf.pes",
        "4x4/Janome/leaf.jef",
        "5x7/Brother/leaf.pes",
        "5x7/Janome/leaf.jef",
    ]
    assert designs_and_sizes(paths) == [("leaf (4x4)", 2), ("leaf (5x7)", 2)]


def test_size_folders_above_machine_folders_split_by_size_only():
    paths = [
        "10x10/Brother Babylock/leaf.pes",
        "10x10/Husqvarna Viking/leaf.hus",
        "13x18/Brother Babylock/leaf.pes",
        "13x18/Husqvarna Viking/leaf.hus",
    ]
    assert designs_and_sizes(paths) == [("leaf (10x10)", 2), ("leaf (13x18)", 2)]


def test_format_words_in_size_folders_do_not_reach_the_name():
    paths = ["PES 4x4/leaf.pes", "JEF 4x4/leaf.jef", "PES 5x7/leaf.pes", "JEF 5x7/leaf.jef"]
    assert designs_and_sizes(paths) == [("leaf (4x4)", 2), ("leaf (5x7)", 2)]


def test_format_suffixes_in_size_folders_do_not_reach_the_name():
    paths = ["4x4_PES/leaf.pes", "4x4_JEF/leaf.jef", "5x7_PES/leaf.pes", "5x7_JEF/leaf.jef"]
    assert designs_and_sizes(paths) == [("leaf (4x4)", 2), ("leaf (5x7)", 2)]


def test_a_size_folder_name_keeps_its_own_spelling():
    paths = [
        "4.5x7 inch/leaf.pes",
        "4.5x7 inch/leaf.exp",
        "6x10 inch/leaf.pes",
        "6x10 inch/leaf.exp",
    ]
    assert names(paths) == ["leaf (4.5x7 inch)", "leaf (6x10 inch)"]


@pytest.mark.parametrize(
    "paths",
    [
        [
            "4x4/Brother/leaf.pes",
            "4x4/Janome/leaf.jef",
            "5x7/Brother/leaf.pes",
            "5x7/Janome/leaf.jef",
        ],
        ["PES 4x4/leaf.pes", "JEF 4x4/leaf.jef", "PES 5x7/leaf.pes", "JEF 5x7/leaf.jef"],
        ["10x10/leaf.pes", "10x10/leaf.exp", "13x18/leaf.pes", "13x18/leaf.exp", "leaf.dst"],
    ],
)
def test_input_order_does_not_change_the_designs(paths):
    expected = group_designs([file(path) for path in paths])
    for permutation in itertools.permutations(paths):
        assert group_designs([file(path) for path in permutation]) == expected


def test_a_file_name_without_a_stem_names_its_design():
    assert names([" .pes", "leaf.pes"]) == [".pes", "leaf"]
