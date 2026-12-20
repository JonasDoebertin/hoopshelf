import hashlib
import io
import zipfile
from pathlib import Path

import pypdf
import pytest
from docx import Document
from PIL import Image

from tests.builders.documents import docx_bytes, pdf_bytes
from tests.builders.embroidery import embroidery_bytes, read_pattern, stitch_count
from tests.builders.images import jpeg_bytes
from tests.builders.scenarios import (
    autumn_leaves_zip,
    christmas_gnome_zip,
    fox_zip,
    school_alphabet_zip,
)
from tests.builders.zips import ZipBuilder

SYSTEM_PREFIXES = ("__MACOSX/", ".DS_Store")


def _read_pattern(tmp_path: Path, fmt: str, data: bytes):
    path = tmp_path / f"pattern.{fmt}"
    path.write_bytes(data)
    return read_pattern(path)


def test_embroidery_formats_round_trip_the_stitch_count(tmp_path: Path):
    for fmt in ("exp", "pes", "jef", "dst", "vp3"):
        pattern = _read_pattern(tmp_path, fmt, embroidery_bytes(fmt, stitches=200, colors=3))
        assert stitch_count(pattern) == 200, fmt
        assert pattern.count_color_changes() == 2, fmt


def test_embroidery_size_matches_requested_millimetres(tmp_path: Path):
    pattern = _read_pattern(tmp_path, "pes", embroidery_bytes("pes", width_mm=60, height_mm=20))
    min_x, _, max_x, max_y = pattern.bounds()
    assert round((max_x - min_x) / 10) == 60
    assert 19 <= max_y / 10 <= 20


def test_hus_is_written_as_the_closest_writable_format(tmp_path: Path):
    pattern = _read_pattern(tmp_path, "jef", embroidery_bytes("hus", stitches=50))
    assert stitch_count(pattern) == 50


def test_pdf_text_and_font_sizes_are_extractable():
    reader = pypdf.PdfReader(
        io.BytesIO(pdf_bytes([("Herbstblätter – Autumn", 24), ("body", 11)], title="T", pages=2))
    )
    assert len(reader.pages) == 2
    text = reader.pages[0].extract_text()
    assert "Herbstblätter – Autumn" in text
    assert "body" in text
    sizes = []
    reader.pages[0].extract_text(visitor_text=lambda _t, _cm, tm, _fd, fs: sizes.append(fs))
    assert 24 in sizes
    assert 11 in sizes
    assert reader.metadata.title == "T"


def test_docx_contains_styled_paragraphs_and_table_cells():
    document = Document(
        io.BytesIO(docx_bytes([("Heading 1", "Title"), ("Normal", "Body")], table_cells=["a", "b"]))
    )
    assert [(p.style.name, p.text) for p in document.paragraphs] == [
        ("Heading 1", "Title"),
        ("Normal", "Body"),
    ]
    assert [cell.text for cell in document.tables[0].rows[0].cells] == ["a", "b"]


def test_jpeg_has_requested_size_and_orientation():
    image = Image.open(io.BytesIO(jpeg_bytes(30, 20, orientation=6)))
    assert image.size == (30, 20)
    assert image.getexif()[0x0112] == 6


def test_raw_cp850_name_has_no_utf8_flag(tmp_path: Path):
    path = ZipBuilder().add_raw_name("Blätter.pes".encode("cp850"), b"x").build(tmp_path / "a.zip")
    with zipfile.ZipFile(path) as archive:
        entry = archive.infolist()[0]
    assert not entry.flag_bits & 0x800
    assert entry.orig_filename.encode("cp437") == "Blätter.pes".encode("cp850")


def test_utf8_flag_is_set_on_request_and_for_non_ascii_names(tmp_path: Path):
    path = (
        ZipBuilder()
        .add_raw_name("ä.pes".encode(), b"x", utf8_flag=True)
        .add("Blätter.pes", b"x")
        .add("plain.pes", b"x")
        .build(tmp_path / "a.zip")
    )
    with zipfile.ZipFile(path) as archive:
        flags = [bool(entry.flag_bits & 0x800) for entry in archive.infolist()]
        assert archive.namelist()[:2] == ["ä.pes", "Blätter.pes"]
    assert flags == [True, True, False]


def test_symlink_encrypted_and_nested_entries(tmp_path: Path):
    inner = ZipBuilder().add("a.exp", b"x")
    path = (
        ZipBuilder()
        .add_symlink("link", "../outside")
        .add_encrypted_flag("secret.pes", b"x")
        .add_nested("PES.zip", inner)
        .build(tmp_path / "a.zip")
    )
    with zipfile.ZipFile(path) as archive:
        link, secret, nested = archive.infolist()
        assert (link.external_attr >> 16) & 0o170000 == 0o120000
        assert archive.read("link") == b"../outside"
        assert secret.flag_bits & 0x1
        assert zipfile.ZipFile(io.BytesIO(archive.read(nested))).namelist() == ["a.exp"]


def test_autumn_leaves_holds_27_files_that_count_plus_system_files(tmp_path: Path):
    path = autumn_leaves_zip(tmp_path / "Herbstblaetter_2026.zip")
    names = zipfile.ZipFile(path).namelist()
    system = [name for name in names if name.startswith(SYSTEM_PREFIXES)]
    counted = [name for name in names if name not in system]
    embroidery = [
        name for name in counted if name.rsplit(".", 1)[-1] in {"exp", "pes", "jef", "dst"}
    ]
    assert len(embroidery) == 24
    assert len(counted) == 27
    assert len(system) == 2
    assert "Herbst_Anleitung.pdf" in counted


def test_autumn_leaves_pdf_carries_the_heading(tmp_path: Path):
    path = autumn_leaves_zip(tmp_path / "a.zip")
    data = zipfile.ZipFile(path).read("Herbst_Anleitung.pdf")
    assert (
        "Herbstblätter – Autumn Leaves Set"
        in pypdf.PdfReader(io.BytesIO(data)).pages[0].extract_text()
    )


def test_school_alphabet_names_the_o_pes_wrongly_by_default(tmp_path: Path):
    names = zipfile.ZipFile(school_alphabet_zip(tmp_path / "a.zip")).namelist()
    assert "ABC_O.pes" in names
    assert "Schul_ABC_O.pes" not in names
    assert len([n for n in names if n.startswith("Schul_ABC_")]) == 77
    correct = zipfile.ZipFile(school_alphabet_zip(tmp_path / "b.zip", misnamed_o=False)).namelist()
    assert "Schul_ABC_O.pes" in correct


def test_fox_holds_only_its_two_designs(tmp_path: Path):
    names = zipfile.ZipFile(fox_zip(tmp_path / "a.zip")).namelist()
    assert sorted(names) == ["FX_0423_4x4.exp", "FX_0423_4x4.pes"]


def test_christmas_gnome_delivers_formats_as_nested_zips(tmp_path: Path):
    archive = zipfile.ZipFile(christmas_gnome_zip(tmp_path / "a.zip"))
    assert sorted(archive.namelist()) == ["Anleitung.docx", "HUS.zip", "JEF.zip", "PES.zip"]
    assert len(zipfile.ZipFile(io.BytesIO(archive.read("PES.zip"))).namelist()) == 2


def _sha256_by_name(archive_path: Path, suffix: str) -> dict[str, str]:
    with zipfile.ZipFile(archive_path) as archive:
        return {
            name: hashlib.sha256(archive.read(name)).hexdigest()
            for name in archive.namelist()
            if name.endswith(suffix)
        }


def test_seed_varies_the_pattern_but_not_between_formats(tmp_path: Path):
    plain = embroidery_bytes("pes")
    assert embroidery_bytes("pes", seed="a") != plain
    assert embroidery_bytes("pes", seed="a") != embroidery_bytes("pes", seed="b")
    shapes = {
        fmt: _read_pattern(tmp_path, fmt, embroidery_bytes(fmt, seed="a")).bounds()
        for fmt in ("pes", "exp")
    }
    assert shapes["pes"] == shapes["exp"]


def test_designs_of_autumn_leaves_differ_within_a_format(tmp_path: Path):
    hashes = _sha256_by_name(autumn_leaves_zip(tmp_path / "autumn.zip"), ".pes")

    assert len(hashes) == 6
    assert len(set(hashes.values())) == 6


def test_letters_of_school_alphabet_differ_within_a_format(tmp_path: Path):
    hashes = _sha256_by_name(school_alphabet_zip(tmp_path / "abc.zip"), ".pes")

    assert len(set(hashes.values())) == 26


def test_sizes_of_christmas_gnome_differ_within_a_format(tmp_path: Path):
    path = christmas_gnome_zip(tmp_path / "gnome.zip")
    with zipfile.ZipFile(path) as archive:
        inner = zipfile.ZipFile(io.BytesIO(archive.read("PES.zip")))
        hashes = {name: hashlib.sha256(inner.read(name)).hexdigest() for name in inner.namelist()}

    assert len(set(hashes.values())) == 2


@pytest.mark.parametrize("seed", [None, "a", "b", "c", "design-7"])
@pytest.mark.parametrize("fmt", ["pes", "jef", "exp", "dst", "vp3"])
def test_embroidery_spans_exactly_the_requested_size(tmp_path: Path, fmt: str, seed: str | None):
    pattern = _read_pattern(
        tmp_path, fmt, embroidery_bytes(fmt, width_mm=40, height_mm=30, stitches=200, seed=seed)
    )

    min_x, min_y, max_x, max_y = pattern.bounds()
    assert ((max_x - min_x) / 10, (max_y - min_y) / 10) == (40.0, 30.0)


def test_jef_carries_a_fixed_date_so_its_bytes_never_change():
    assert b"20260101000000" in embroidery_bytes("jef")
