import pytest

from hoopshelf.ingest.titles import TitleSuggestion, clean_zip_name, suggest_title


@pytest.mark.parametrize(
    ("zip_name", "expected"),
    [
        ("Herbstblaetter_2026.zip", "Herbstblaetter 2026"),
        ("Autumn-Leaves-Set.zip", "Autumn Leaves Set"),
        ("schulalphabet_applikation (1).zip", "Schulalphabet Applikation"),
        ("Weihnachts+Wichtel.ZIP", "Weihnachts Wichtel"),
        ("gnome.v2.zip", "Gnome V2"),
        ("FX_0423_4x4.zip", "FX 0423 4x4"),
        ("FOX_IN_THE_WOODS.zip", "FOX IN THE WOODS"),
        ("___.zip", "___"),
        (".zip", "Pattern"),
    ],
)
def test_clean_zip_name(zip_name, expected):
    assert clean_zip_name(zip_name) == expected


def test_pdf_heading_wins():
    suggestion = suggest_title(
        "Herbstblaetter_2026.zip", [None, "Herbstblätter – Autumn Leaves Set"]
    )

    assert suggestion == TitleSuggestion(
        "Herbstblätter – Autumn Leaves Set", "pdf_heading", "Herbstblätter – Autumn Leaves Set"
    )


def test_zip_name_is_the_fallback():
    assert suggest_title("Herbstblaetter_2026.zip", []) == TitleSuggestion(
        "Herbstblaetter 2026", "zip_name", "Herbstblaetter_2026.zip"
    )
