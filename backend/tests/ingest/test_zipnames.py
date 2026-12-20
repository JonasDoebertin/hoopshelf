import zipfile
from io import BytesIO
from pathlib import PurePosixPath

import pytest
from builders.zips import ZipBuilder

from hoopshelf.ingest.zipnames import (
    UnsafePath,
    decode_zip_name,
    is_system_file,
    numbered_component,
    raw_name,
    safe_relative_path,
    sanitize_component,
)


def test_decodes_windows_umlauts():
    assert decode_zip_name("Herbstblätter.pes".encode("cp850"), False) == "Herbstblätter.pes"


def test_decodes_utf8_without_flag():
    assert decode_zip_name("Blätter.pes".encode(), False) == "Blätter.pes"


def test_decodes_utf8_with_flag():
    assert decode_zip_name("Blätter.pes".encode(), True) == "Blätter.pes"


def test_rejects_invalid_utf8_with_flag():
    with pytest.raises(UnsafePath):
        decode_zip_name("Blätter".encode("cp850"), True)


def test_normalizes_decomposed_names():
    assert decode_zip_name("Bla\u0308tter.exp".encode("utf-8"), True) == "Bl\u00e4tter.exp"


def test_normalizes_decomposed_names_without_flag():
    assert decode_zip_name("Bla\u0308tter.exp".encode("utf-8"), False) == "Bl\u00e4tter.exp"


def _only_info(archive: bytes) -> zipfile.ZipInfo:
    with zipfile.ZipFile(BytesIO(archive)) as zf:
        return zf.infolist()[0]


@pytest.mark.parametrize("utf8_flag", [True, False])
def test_raw_name_recovers_stored_bytes(utf8_flag):
    stored = "Blätter.pes".encode("utf-8" if utf8_flag else "cp850")
    archive = ZipBuilder().add_raw_name(stored, b"x", utf8_flag).to_bytes()
    assert raw_name(_only_info(archive)) == stored


def test_raw_name_roundtrips_into_decoding():
    stored = "Herbstblätter.pes".encode("cp850")
    info = _only_info(ZipBuilder().add_raw_name(stored, b"x", False).to_bytes())
    assert decode_zip_name(raw_name(info), bool(info.flag_bits & 0x800)) == "Herbstblätter.pes"


@pytest.mark.parametrize(
    "name",
    [
        "__MACOSX/._A.pes",
        "__macosx/A.pes",
        ".DS_Store",
        "sub/Thumbs.db",
        "THUMBS.DB",
        "desktop.ini",
        "Desktop.INI",
        "._A.pes",
        "~$Anleitung.docx",
        ".Spotlight-V100/store.db",
        ".Trashes/501/x",
        "ehthumbs.db",
    ],
)
def test_system_files(name):
    assert is_system_file(PurePosixPath(name))


@pytest.mark.parametrize("name", ["PES/A.pes", "a/b/c.pdf", "my.DS_Store.pes", "x~$y.docx"])
def test_ordinary_file_is_not_a_system_file(name):
    assert not is_system_file(PurePosixPath(name))


@pytest.mark.parametrize(
    "name",
    [
        "../evil.txt",
        "a/../../etc/passwd",
        "a\\..\\..\\b",
        "",
        "..",
        "a/..",
        "/../x",
        ".",
        "/",
        "C:\\",
        "a\x00b",
    ],
)
def test_rejects_paths_that_leave_the_folder(name):
    with pytest.raises(UnsafePath):
        safe_relative_path(name)


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("/abs/A.pes", "abs/A.pes"),
        ("//abs//A.pes", "abs/A.pes"),
        ("C:\\Users\\x\\A.pes", "Users/x/A.pes"),
        ("c:/x/A.pes", "x/A.pes"),
        ("./a//b.pes", "a/b.pes"),
        ("a\\b.pes", "a/b.pes"),
        ("dir/", "dir"),
        ("a/./b", "a/b"),
    ],
)
def test_contains_odd_paths(name, expected):
    assert safe_relative_path(name) == PurePosixPath(expected)


def test_sanitizes_names_for_network_shares():
    assert sanitize_component('a<b>:"|?*.pes') == "a_b______.pes"
    assert sanitize_component("name. ") == "name"
    assert sanitize_component("CON.txt") == "_CON.txt"
    assert len(sanitize_component("x" * 300 + ".pes").encode()) <= 200
    assert sanitize_component("x" * 300 + ".pes").endswith(".pes")


def test_replaces_control_characters():
    assert sanitize_component("a\tb\nc\x7f.pes") == "a_b_c_.pes"


@pytest.mark.parametrize("name", ["nul", "Aux.pes", "COM1", "lpt9.txt", "con .txt"])
def test_prefixes_device_names(name):
    assert sanitize_component(name) == f"_{name}"


@pytest.mark.parametrize("name", ["console.pes", "COM10.pes", "aux1"])
def test_keeps_names_that_only_resemble_device_names(name):
    assert sanitize_component(name) == name


def test_empty_result_gets_placeholder():
    assert sanitize_component("...") == "_"
    assert sanitize_component("") == "_"


def test_shortens_on_character_boundaries():
    shortened = sanitize_component("ä" * 150 + ".pes")
    assert len(shortened.encode()) <= 200
    assert shortened.endswith(".pes")
    shortened.encode()


def test_shortens_names_without_extension():
    assert len(sanitize_component("x" * 300).encode()) == 200


@pytest.mark.parametrize(
    ("name", "number", "expected"),
    [
        ("a.pes", 2, "a (2).pes"),
        ("README", 3, "README (3)"),
        (".hidden", 2, ".hidden (2)"),
        ("x.tar.gz", 2, "x.tar (2).gz"),
    ],
)
def test_numbers_names_before_the_extension(name, number, expected):
    assert numbered_component(name, number) == expected


def test_numbered_names_stay_within_the_length_limit():
    numbered = numbered_component(sanitize_component("ä" * 150 + ".pes"), 12)
    assert len(numbered.encode()) <= 200
    assert numbered.endswith(" (12).pes")


def test_numbered_names_with_overlong_extensions_stay_within_the_length_limit():
    numbered = numbered_component("a." + "x" * 198, 2)
    assert len(numbered.encode()) <= 200
    assert numbered.endswith(" (2)")
