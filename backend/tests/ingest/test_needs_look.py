from string import ascii_uppercase

from hoopshelf.ingest.needs_look import assess_designs


def test_school_alphabet():
    designs = {
        i: (f"Letter_{c}", ["EXP", "PES", "VP3"]) for i, c in enumerate(ascii_uppercase[:25])
    }
    designs[100] = ("Schul_ABC_O", ["EXP", "VP3"])
    designs[101] = ("ABC_O", ["PES"])
    result = assess_designs(designs)
    assert {i for i, a in result.items() if a.needs_look} == {100, 101}
    assert result[100].missing_formats == ("PES",)
    assert result[101].missing_formats == ("EXP", "VP3")
    assert result[101].likely_match == 100
    assert result[100].likely_match is None


def test_two_misnamed_files_find_their_own_partners():
    designs = {
        i: (f"Letter_{c}", ["EXP", "PES", "VP3"]) for i, c in enumerate(ascii_uppercase[:20])
    }
    designs[100] = ("Schul_ABC_O", ["EXP", "VP3"])
    designs[101] = ("Schul_ABC_Q", ["EXP", "VP3"])
    designs[102] = ("ABC_O", ["PES"])
    designs[103] = ("ABC_Q", ["PES"])
    result = assess_designs(designs)
    assert result[102].likely_match == 100
    assert result[103].likely_match == 101
    assert result[100].likely_match is None
    assert result[101].likely_match is None


def test_designs_with_equally_many_formats_do_not_point_at_each_other():
    designs = {i: (f"Letter_{c}", ["EXP", "PES"]) for i, c in enumerate(ascii_uppercase[:20])}
    designs[100] = ("A", ["PES"])
    designs[101] = ("B", ["EXP"])
    result = assess_designs(designs)
    assert result[100].needs_look
    assert result[101].needs_look
    assert result[100].likely_match is None
    assert result[101].likely_match is None


def test_half_the_set_in_fewer_formats_is_quiet():
    designs = {i: (f"Big {i}", ["EXP", "PES", "JEF", "DST"]) for i in range(6)}
    designs.update({i: (f"Small {i}", ["EXP", "PES"]) for i in range(6, 12)})
    assert not any(a.needs_look for a in assess_designs(designs).values())


def test_a_bonus_format_is_quiet():
    designs = {i: (f"D{i}", ["EXP", "PES"]) for i in range(10)}
    designs[0] = ("D0", ["EXP", "PES", "XXX"])
    assert not any(a.needs_look for a in assess_designs(designs).values())


def test_a_doubled_format_is_flagged():
    result = assess_designs({1: ("A", ["PES", "PES", "EXP"])})
    assert result[1].duplicate_formats == ("PES",)
    assert result[1].needs_look


def test_single_design_is_quiet():
    assert not assess_designs({1: ("A", ["EXP", "PES"])})[1].needs_look


def test_two_designs_are_quiet():
    result = assess_designs({1: ("A", ["EXP", "PES"]), 2: ("B", ["PES"])})
    assert not any(a.needs_look for a in result.values())


def test_designs_that_need_no_look_get_no_likely_match():
    result = assess_designs({1: ("a", ["PES"]), 2: ("b", ["PES"]), 3: ("c", ["EXP", "DST"])})
    assert not result[1].needs_look
    assert not result[2].needs_look
    assert result[1].likely_match is None
    assert result[2].likely_match is None
