from pathlib import PurePosixPath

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
