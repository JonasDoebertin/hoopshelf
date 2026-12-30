import pytest

from hoopshelf.ingest.instructions import DesignOfInstruction


def design_for(instruction, embroidery_files):
    return DesignOfInstruction(embroidery_files.items()).find(instruction)


LETTERS = {"Q.exp": 1, "Q.pes": 1, "R.exp": 2, "R.pes": 2}


def test_an_instruction_joins_the_design_with_its_name():
    assert design_for("R.pdf", LETTERS) == 2


@pytest.mark.parametrize("name", ["PDF/r.pdf", "Docs/R.docx"])
def test_the_name_counts_in_any_folder(name):
    assert design_for(name, LETTERS) == 2


def test_an_instruction_with_another_name_is_for_the_whole_pattern():
    assert design_for("Manual.pdf", LETTERS) is None


def test_an_instruction_joins_the_only_design_in_its_folder():
    files = {"Set/Rose/Rose.exp": 1, "Set/Rose/PES/Rose.pes": 1, "Set/Tulip/Tulip.exp": 2}

    assert design_for("Set/Rose/_Overview.pdf", files) == 1
    assert design_for("Set/Manual.pdf", files) is None
    assert design_for("Manual.pdf", files) is None


def test_a_folder_with_several_designs_does_not_decide():
    files = {"Rose/Rose 10x10.exp": 1, "Rose/Rose 13x18.exp": 2}

    assert design_for("Rose/Rose.pdf", files) is None
    assert design_for("Rose/Rose 13x18.pdf", files) == 2


def test_designs_of_the_same_name_are_told_apart_by_their_folder():
    files = {"4x4/Fox.exp": 1, "5x7/Fox.exp": 2}

    assert design_for("5x7/Fox.pdf", files) == 2
    assert design_for("PDF/Fox.pdf", files) is None


def test_folders_are_compared_in_one_unicode_form():
    assert design_for("Fu\u0308chse/a.pdf", {"F\u00fcchse/Fox.exp": 1, "Owl.exp": 2}) == 1


def test_without_designs_every_instruction_is_general():
    assert design_for("R.pdf", {}) is None
