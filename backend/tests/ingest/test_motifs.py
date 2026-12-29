import pytest

from hoopshelf.ingest.motifs import Motif, SizedDesign, find_motifs


def motifs_of(*designs):
    """Designs as a name, or a name with its measured width and height in mm."""
    sized = []
    for number, design in enumerate(designs, start=1):
        name, *size = (design,) if isinstance(design, str) else design
        sized.append(SizedDesign(number, name, *(size or (None, None))))
    return {motif.title: list(motif.design_ids) for motif in find_motifs(sized)}


@pytest.mark.parametrize(
    "names",
    [
        ("Oak leaf 10x10", "Oak leaf 13x18"),
        ("Oak leaf (10x10)", "Oak leaf (13x18)"),
        ("oak_leaf_10x10cm", "oak_leaf_13 x 18 cm"),
        ("Oak-leaf-18cm", "Oak-leaf-26cm"),
        ("Oak leaf 4.5x4.5", "Oak leaf 5×7"),
        ("Oak leaf 100mm", "Oak leaf 5in"),
        ("10x10_Oak leaf", "13x18_Oak leaf"),
        ("OakLeaf10x10", "OakLeaf13x18"),
        ("Oak leaf small", "Oak leaf Big", "Oak leaf-XXL"),
        ("Oak_leaf_S", "Oak_leaf_M", "Oak_leaf_L"),
        ("Oak leaf", "Oak leaf klein"),
        ("Oak leaf S 10x10", "Oak leaf L 13x18"),
    ],
)
def test_sizes_of_one_motif_belong_together(names):
    [design_ids] = motifs_of(*names).values()

    assert design_ids == list(range(1, len(names) + 1))


def test_motifs_are_titled_without_their_size():
    assert motifs_of(
        "HB_eiche_10x10", "HB_eiche_13x18", "HB_13x18_ahorn", "acorn (10x10)", "Fern 10x10 v2"
    ) == {"HB eiche": [1, 2], "HB ahorn": [3], "Acorn": [4], "Fern v2": [5]}


def test_bare_numbers_are_sizes_when_they_fit_the_measurements():
    assert motifs_of(
        ("HB_eiche_100", 94, 98),
        ("HB_eiche_130", 126, 178),
        ("HB_ahorn_10", 99, 80),
        ("HB_ahorn_18", 130, 175),
    ) == {"HB eiche": [1, 2], "HB ahorn": [3, 4]}


@pytest.mark.parametrize(
    "designs",
    [
        [(f"Motif {number}", 95, 95) for number in range(1, 25)],
        [("Motif 8", 80, 80), ("Motif 9", 80, 80), ("Motif 10", 80, 80)],
        ["Star_100", "Star_130"],
        [("Star_100", 95, 95)],
        ["Letter A", "Letter L", "Letter M", "Letter S"],
        ["Letter S", "Fuchs klein"],
        ["Klaetsch Affe", "Klaetsch Einhorn"],
        ["Kreuz", "Kreuz-Ass"],
    ],
)
def test_numbers_and_words_that_are_no_sizes_stay_in_the_name(designs):
    assert len(motifs_of(*designs)) == len(designs)


def test_names_that_are_only_sizes_are_one_motif_without_a_title():
    assert find_motifs(
        [SizedDesign(1, "10x10", None, None), SizedDesign(2, "13x18", None, None)]
    ) == [Motif(title="", design_ids=(1, 2))]
