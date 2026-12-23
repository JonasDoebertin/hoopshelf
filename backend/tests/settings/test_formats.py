from hoopshelf.settings.formats import sort_formats


def test_sort_formats_puts_preferred_first_then_tile_order():
    assert sort_formats({"DST", "JEF", "PES", "EXP"}, "EXP") == ["EXP", "PES", "JEF", "DST"]
    assert sort_formats({"HUS", "PES", "JEF"}, "EXP") == ["PES", "JEF", "HUS"]
    assert sort_formats({"SEW", "PCS", "PES"}, "PES") == ["PES", "PCS", "SEW"]
