from hoopshelf.naturalsort import natural_sort_key


def test_numbers_compare_by_value_and_letters_ignore_case():
    names = ["leaf 10", "Leaf 2", "acorn", "leaf 1b"]

    assert sorted(names, key=natural_sort_key) == ["acorn", "leaf 1b", "Leaf 2", "leaf 10"]
