import pytest

from hoopshelf.ingest.classify import (
    EMBROIDERY_EXTENSIONS,
    READABLE_EMBROIDERY_EXTENSIONS,
    classify_file,
)


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("A.PES", ("embroidery", "PES")),
        ("x.art", ("embroidery", "ART")),
        ("x.ART70", ("embroidery", "ART70")),
        ("x.art80", ("embroidery", "ART80")),
        ("x.art90", ("embroidery", "ART90")),
        ("x.inf", ("other", None)),
        ("x.dgt", ("other", None)),
        ("Foto.JPG", ("image", None)),
        ("Anleitung.docx", ("instruction", None)),
        ("alt.doc", ("instruction", None)),
        ("Herbst_Anleitung.pdf", ("instruction", None)),
        ("Lizenz.txt", ("other", None)),
        ("winmail.dat", ("other", None)),
        ("logo.svg", ("other", None)),
        ("Shop-Link.url", ("other", None)),
        ("run.nc", ("other", None)),
        ("a.U00", ("embroidery", "U00")),
        ("a.e00", ("embroidery", "E00")),
        ("a.z02", ("embroidery", "Z02")),
        ("README", ("other", None)),
    ],
)
def test_classifies_by_extension(name, expected):
    assert classify_file(name) == expected


def test_readable_embroidery_extensions_come_from_pyembroidery():
    assert {"pes", "dst", "exp", "jef", "vp3", "hus", "xxx"} <= READABLE_EMBROIDERY_EXTENSIONS
    assert "dat" not in READABLE_EMBROIDERY_EXTENSIONS


def test_unreadable_formats_are_embroidery_but_not_readable():
    assert "art" in EMBROIDERY_EXTENSIONS
    assert "art" not in READABLE_EMBROIDERY_EXTENSIONS
