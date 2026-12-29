from pathlib import PurePosixPath

import pytest

from hoopshelf.ingest.titles import (
    TitleSuggestion,
    clean_design_name,
    clean_zip_name,
    folder_of_all,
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


@pytest.mark.parametrize(
    ("heading", "names"),
    [
        ("Autumn Leaves", {"folder_name": "Leaves"}),
        ("Herbstblätter", {"folder_name": "Herbstblaetter"}),
        ("Herbstblätter im Rahmen", {"folder_name": "Herbst"}),
        ("Fox in the Woods", {"design_names": ["fox_10x10"]}),
        ("Fox in the Woods", {"design_names": ["FX 0423"]}),
    ],
)
def test_a_heading_about_the_pattern_wins(heading, names):
    assert suggest_title("0423.zip", [heading], **names).title == heading


@pytest.mark.parametrize("heading", ["Production Worksheet", "STITCH SHOP!", "Embroidery Files"])
def test_a_heading_that_shares_no_word_with_the_names_is_passed_over(heading):
    suggestion = suggest_title("Embroidery_Files_Fox.zip", [heading, "The Fox"])

    assert (suggestion.title, suggestion.source) == ("The Fox", "pdf_heading")


def test_one_design_of_several_does_not_name_the_pattern():
    suggestion = suggest_title(
        "download.zip", ["Clubs"], folder_name="Playing-Cards", design_names=["Clubs", "Hearts"]
    )

    assert suggestion == TitleSuggestion("Playing Cards", "folder_name", "Playing-Cards")


def test_the_folder_comes_before_the_zip_name():
    assert suggest_title("Shop_Download_08.zip", [], folder_name="sewing_machine") == (
        TitleSuggestion("Sewing Machine", "folder_name", "sewing_machine")
    )


@pytest.mark.parametrize(
    "folder_name", [None, "PES", "Download", "Stickdateien", "13x18", "Alle Formate"]
)
def test_a_folder_that_names_nothing_is_passed_over(folder_name):
    assert suggest_title("fox.zip", [], folder_name=folder_name).source == "zip_name"


@pytest.mark.parametrize(
    ("paths", "expected"),
    [
        (["Fox/PES/fox.pes", "Fox/fox.dst"], "Fox"),
        (["PES/fox.pes", "DST/fox.dst"], None),
        (["Fox/fox.pes", "fox.dst"], None),
        (["fox.pes"], None),
        ([], None),
    ],
)
def test_folder_of_all(paths, expected):
    assert folder_of_all([PurePosixPath(path) for path in paths]) == expected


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


@pytest.mark.parametrize(
    ("design_name", "title"),
    [
        ("fox  cute", "Fox Cute"),
        ("a__ b", "A B"),
        ("bunny _small", "Bunny Small"),
        ("_ fox _", "Fox"),
        ("Fox  Cute", "Fox Cute"),
        ("fox\u00a0 cute", "Fox Cute"),
        (" _ ", "_"),
    ],
)
def test_design_names_with_separators_in_a_row_become_a_title(design_name, title):
    assert clean_design_name(design_name) == title
