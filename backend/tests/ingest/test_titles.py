from pathlib import PurePosixPath

import pytest

from hoopshelf.ingest.titles import (
    TitleSuggestion,
    clean_zip_name,
    pdfs_in_title_order,
    suggest_title,
)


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
        ("  .zip", "Pattern"),
        ("..zip", "Pattern"),
        ("(1).zip", "(1)"),
        ("Leaves (2026).zip", "Leaves (2026)"),
        ("leaves (12).zip", "Leaves"),
        ("\u00df_set.zip", "\u00df Set"),
        ("\u00e4pfel_set.zip", "\u00c4pfel Set"),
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


def test_pdfs_are_tried_by_folder_depth_then_natural_name():
    paths = [
        PurePosixPath("Anleitung/b.pdf"),
        PurePosixPath("Anleitung 10.pdf"),
        PurePosixPath("Anleitung 2.PDF"),
        PurePosixPath("readme.docx"),
        PurePosixPath("A/B/a.pdf"),
    ]

    assert pdfs_in_title_order(paths) == [
        PurePosixPath("Anleitung 2.PDF"),
        PurePosixPath("Anleitung 10.pdf"),
        PurePosixPath("Anleitung/b.pdf"),
        PurePosixPath("A/B/a.pdf"),
    ]
