import pytest

from hoopshelf.previews.hoops import hoop_for


@pytest.mark.parametrize(
    ("width_mm", "height_mm", "expected"),
    [
        (94, 98, "10x10"),
        (100, 100, "10x10"),
        (170, 120, "13x18"),
        (120, 170, "13x18"),
        (150, 250, "16x26"),
        (500, 500, None),
    ],
)
def test_design_gets_the_smallest_hoop_it_fits_in(width_mm, height_mm, expected):
    assert hoop_for(width_mm, height_mm) == expected
