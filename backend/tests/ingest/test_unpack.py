import hashlib
import random
import struct
import tracemalloc
import zipfile
from pathlib import Path, PurePosixPath

import pytest
from builders.scenarios import autumn_leaves_zip, christmas_gnome_zip
from builders.zips import ZipBuilder

from hoopshelf.ingest.errors import IngestError
from hoopshelf.ingest.limits import IngestLimits, UnpackBudget
from hoopshelf.ingest.unpack import UnpackResult, unpack_zip

_LOCAL_HEADER_BYTES = 30


def _noise(size: int, seed: int = 1) -> bytes:
    return random.Random(seed).randbytes(size)


@pytest.fixture
def target(tmp_path: Path) -> Path:
    return tmp_path / "staging" / "target"


def _unpack(tmp_path: Path, archive: ZipBuilder, target: Path, **limits) -> UnpackResult:
    return unpack_zip(archive.build(tmp_path / "upload.zip"), target, IngestLimits(**limits))


def _rejects(tmp_path: Path, archive: ZipBuilder, target: Path, code: str, **limits) -> None:
    with pytest.raises(IngestError) as caught:
        _unpack(tmp_path, archive, target, **limits)
    assert caught.value.code == code
    assert not target.exists()


def _stored(result: UnpackResult) -> dict[str, str]:
    return {file.original_path: str(file.stored_path) for file in result.files}


def _tree(target: Path) -> set[str]:
    return {path.relative_to(target).as_posix() for path in target.rglob("*") if path.is_file()}


def _flip_entry_data(path: Path) -> None:
    data = bytearray(path.read_bytes())
    name_length, extra_length = struct.unpack_from("<HH", data, 26)
    compressed_size = struct.unpack_from("<I", data, 18)[0]
    start = _LOCAL_HEADER_BYTES + name_length + extra_length
    for offset in range(start + compressed_size // 4, start + compressed_size // 2):
        data[offset] ^= 0xFF
    path.write_bytes(bytes(data))


def test_unpacks_and_hashes(tmp_path, target):
    first, second = _noise(5000, seed=1), b"second file\n" * 50
    result = _unpack(tmp_path, ZipBuilder().add("A.pes", first).add("sub/B.exp", second), target)

    assert [(f.original_path, f.stored_path, f.size_bytes, f.sha256) for f in result.files] == [
        ("A.pes", PurePosixPath("A.pes"), 5000, hashlib.sha256(first).hexdigest()),
        ("sub/B.exp", PurePosixPath("sub/B.exp"), len(second), hashlib.sha256(second).hexdigest()),
    ]
    assert (target / "A.pes").read_bytes() == first
    assert (target / "sub" / "B.exp").read_bytes() == second
    assert result.skipped_system_files == 0


def test_path_traversal_rejects_the_archive(tmp_path, target):
    archive = ZipBuilder().add("fine.pes", b"x").add("../evil.txt", b"evil")

    _rejects(tmp_path, archive, target, "unsafe_path")

    assert not (target.parent / "evil.txt").exists()
    assert not (tmp_path / "evil.txt").exists()


def test_directory_entry_with_parent_reference_rejects_the_archive(tmp_path, target):
    _rejects(tmp_path, ZipBuilder().add("a/../../", b""), target, "unsafe_path")


def test_absolute_path_stays_inside(tmp_path, target):
    archive = ZipBuilder().add("/etc/passwd.txt", b"a").add("C:\\Windows\\x.pes", b"b")

    result = _unpack(tmp_path, archive, target)

    assert _stored(result) == {"etc/passwd.txt": "etc/passwd.txt", "Windows/x.pes": "Windows/x.pes"}
    assert _tree(target) == {"etc/passwd.txt", "Windows/x.pes"}


def test_backslash_names_become_folders(tmp_path, target):
    result = _unpack(tmp_path, ZipBuilder().add_raw_name(b"PES\\A.pes", b"x"), target)

    assert _stored(result) == {"PES/A.pes": "PES/A.pes"}


def test_directory_entries_are_not_files(tmp_path, target):
    archive = ZipBuilder().add("./", b"").add("PES/", b"").add("PES\\", b"").add("PES/A.pes", b"x")

    result = _unpack(tmp_path, archive, target)

    assert _stored(result) == {"PES/A.pes": "PES/A.pes"}


def test_symlink_entries_are_skipped(tmp_path, target):
    archive = ZipBuilder().add_symlink("link.pes", "/etc/passwd").add("A.pes", b"x")

    result = _unpack(tmp_path, archive, target)

    assert _stored(result) == {"A.pes": "A.pes"}
    assert not (target / "link.pes").exists()
    assert not (target / "link.pes").is_symlink()
    assert result.skipped_system_files == 0


def test_symlink_entry_with_parent_reference_rejects_the_archive(tmp_path, target):
    _rejects(tmp_path, ZipBuilder().add_symlink("../link", "/etc"), target, "unsafe_path")


def test_ratio_limit(tmp_path, target):
    archive = ZipBuilder().add("zeros.pes", bytes(1024**2))

    _rejects(
        tmp_path,
        archive,
        target,
        "suspicious_compression",
        max_compression_ratio=10,
        ratio_check_floor_bytes=1024,
    )


def test_ratio_is_only_checked_above_the_floor(tmp_path, target):
    result = _unpack(
        tmp_path,
        ZipBuilder().add("zeros.pes", bytes(64 * 1024)),
        target,
        max_compression_ratio=10,
        ratio_check_floor_bytes=128 * 1024,
    )

    assert result.files[0].size_bytes == 64 * 1024


def test_total_size_limit(tmp_path, target):
    archive = ZipBuilder().add("A.pes", _noise(600, 1)).add("B.pes", _noise(600, 2))

    _rejects(tmp_path, archive, target, "unpacked_too_large", max_total_bytes=1000)


def test_single_file_limit(tmp_path, target):
    archive = ZipBuilder().add("A.pes", _noise(50)).add("B.pes", _noise(200))

    _rejects(tmp_path, archive, target, "file_too_large", max_file_bytes=100)


def test_entry_count_limit(tmp_path, target):
    archive = ZipBuilder().add("A.pes", b"a").add("B.pes", b"b").add("C.pes", b"c")

    _rejects(tmp_path, archive, target, "too_many_files", max_entries=2)


def test_entry_count_includes_nested_archives(tmp_path, target):
    inner = ZipBuilder().add("A.pes", b"a").add("B.pes", b"b")
    archive = ZipBuilder().add_nested("PES.zip", inner).add("C.pes", b"c")

    _rejects(tmp_path, archive, target, "too_many_files", max_entries=3)


@pytest.mark.parametrize(
    ("limits", "code"),
    [
        ({"max_file_bytes": 100_000}, "file_too_large"),
        ({"max_total_bytes": 150_000}, "unpacked_too_large"),
        (
            {"max_compression_ratio": 10, "ratio_check_floor_bytes": 1024},
            "suspicious_compression",
        ),
    ],
)
def test_limits_hold_on_written_bytes_without_declared_sizes(
    tmp_path, target, monkeypatch, limits, code
):
    checked_sizes = _record_written_sizes(monkeypatch)
    monkeypatch.setattr(UnpackBudget, "check_declared_size", lambda *arguments: None)
    archive = ZipBuilder().add("A.pes", _noise(100_000, 1)).add("B.pes", bytes(200_000))

    _rejects(tmp_path, archive, target, code, **limits)
    assert max(checked_sizes) < 200_000


def test_written_bytes_are_checked_in_chunks(tmp_path, target, monkeypatch):
    checked_sizes = _record_written_sizes(monkeypatch)

    _unpack(tmp_path, ZipBuilder().add("A.pes", _noise(200_000)), target)

    assert checked_sizes == [65536, 131072, 196608, 200_000]


def _record_written_sizes(monkeypatch) -> list[int]:
    checked_sizes = []
    original_check = UnpackBudget.check_written_size

    def record(self, name, size, compressed_size):
        checked_sizes.append(size)
        original_check(self, name, size, compressed_size)

    monkeypatch.setattr(UnpackBudget, "check_written_size", record)
    return checked_sizes


def test_corrupt_entry(tmp_path, target):
    path = ZipBuilder().add("A.pes", _noise(20_000)).build(tmp_path / "upload.zip")
    _flip_entry_data(path)

    with pytest.raises(IngestError) as caught:
        unpack_zip(path, target)

    assert caught.value.code == "damaged_zip"
    assert not target.exists()


def test_truncated_archive_is_damaged(tmp_path, target):
    path = ZipBuilder().add("A.pes", _noise(5000)).build(tmp_path / "upload.zip")
    path.write_bytes(path.read_bytes()[:3000])

    with pytest.raises(IngestError) as caught:
        unpack_zip(path, target)

    assert caught.value.code == "damaged_zip"


def test_invalid_utf8_name_with_utf8_flag_is_damaged(tmp_path, target):
    archive = ZipBuilder().add_raw_name(b"Bl\xe4tter.pes", b"x", utf8_flag=True)

    _rejects(tmp_path, archive, target, "damaged_zip")


def test_encrypted_entry(tmp_path, target):
    archive = ZipBuilder().add("A.pes", b"x").add_encrypted_flag("secret.pes", b"x")

    _rejects(tmp_path, archive, target, "encrypted_zip")


def test_not_a_zip(tmp_path, target):
    path = tmp_path / "upload.zip"
    path.write_text("This is a text file.\n")

    with pytest.raises(IngestError) as caught:
        unpack_zip(path, target)

    assert caught.value.code == "not_a_zip"
    assert not target.exists()


def test_empty_file_is_not_a_zip(tmp_path, target):
    path = tmp_path / "upload.zip"
    path.write_bytes(b"")

    with pytest.raises(IngestError) as caught:
        unpack_zip(path, target)

    assert caught.value.code == "not_a_zip"


def test_system_files_are_skipped_and_counted(tmp_path, target):
    archive = (
        ZipBuilder()
        .add("A.pes", b"x")
        .add("__MACOSX/._A.pes", b"x")
        .add(".DS_Store", b"x")
        .add("sub/desktop.ini", b"x")
        .add("Thumbs.db ", b"x")
    )

    result = _unpack(tmp_path, archive, target)

    assert _stored(result) == {"A.pes": "A.pes"}
    assert _tree(target) == {"A.pes"}
    assert result.skipped_system_files == 4


def test_names_are_decoded_from_raw_bytes(tmp_path, target):
    archive = (
        ZipBuilder()
        .add_raw_name("Herbstblätter.pes".encode("cp850"), b"a")
        .add_raw_name("Bla\u0308tter.exp".encode(), b"b", utf8_flag=True)
    )

    result = _unpack(tmp_path, archive, target)

    assert _stored(result) == {
        "Herbstblätter.pes": "Herbstblätter.pes",
        "Blätter.exp": "Blätter.exp",
    }


def test_unsafe_characters_are_sanitized_in_the_stored_path(tmp_path, target):
    result = _unpack(tmp_path, ZipBuilder().add("Set: Herbst/CON.pes", b"x"), target)

    assert _stored(result) == {"Set: Herbst/CON.pes": "Set_ Herbst/_CON.pes"}


def test_nested_zip_becomes_a_folder(tmp_path, target):
    inner = ZipBuilder().add("A.pes", b"inner")
    result = _unpack(tmp_path, ZipBuilder().add_nested("PES.zip", inner), target)

    assert len(result.files) == 1
    assert result.files[0].stored_path == PurePosixPath("PES/A.pes")
    assert result.files[0].original_path == "PES.zip/A.pes"
    assert not (target / "PES.zip").exists()
    assert _tree(target) == {"PES/A.pes"}


def test_nested_archive_bytes_do_not_count_after_unpacking(tmp_path, target):
    inner = ZipBuilder().add("A.pes", _noise(400, 1))
    archive = ZipBuilder().add_nested("PES.zip", inner).add("B.pes", _noise(400, 2))

    result = _unpack(tmp_path, archive, target, max_total_bytes=1000)

    assert _stored(result) == {"PES.zip/A.pes": "PES/A.pes", "B.pes": "B.pes"}


def test_christmas_gnome_unpacks_every_format_folder(tmp_path, target):
    result = unpack_zip(christmas_gnome_zip(tmp_path / "upload.zip"), target)

    assert sorted(_stored(result).values()) == [
        "Anleitung.docx",
        "HUS/Wichtel_gross.hus",
        "HUS/Wichtel_klein.hus",
        "JEF/Wichtel_gross.jef",
        "JEF/Wichtel_klein.jef",
        "PES/Wichtel_gross.pes",
        "PES/Wichtel_klein.pes",
    ]
    assert _tree(target) == set(_stored(result).values())


def test_autumn_leaves_keeps_27_files_and_skips_2(tmp_path, target):
    result = unpack_zip(autumn_leaves_zip(tmp_path / "upload.zip"), target)

    assert len(result.files) == 27
    assert result.skipped_system_files == 2


def test_third_level_archive_is_kept_as_a_file(tmp_path, target):
    third = ZipBuilder().add("deep.pes", b"deep")
    second = ZipBuilder().add("A.pes", b"a").add_nested("Inner.zip", third)
    result = _unpack(tmp_path, ZipBuilder().add_nested("PES.zip", second), target)

    assert _stored(result) == {"PES.zip/A.pes": "PES/A.pes", "PES.zip/Inner.zip": "PES/Inner.zip"}
    assert zipfile.ZipFile(target / "PES" / "Inner.zip").namelist() == ["deep.pes"]


def test_depth_limit_of_one_keeps_nested_archives(tmp_path, target):
    inner = ZipBuilder().add("A.pes", b"a")
    result = _unpack(
        tmp_path, ZipBuilder().add_nested("PES.zip", inner), target, max_nested_depth=1
    )

    assert _stored(result) == {"PES.zip": "PES.zip"}


def test_nested_archive_count_limit_keeps_the_rest(tmp_path, target):
    archive = (
        ZipBuilder()
        .add_nested("PES.zip", ZipBuilder().add("A.pes", b"a"))
        .add_nested("JEF.zip", ZipBuilder().add("A.jef", b"a"))
    )

    result = _unpack(tmp_path, archive, target, max_nested_archives=1)

    assert _stored(result) == {"PES.zip/A.pes": "PES/A.pes", "JEF.zip": "JEF.zip"}


def test_damaged_nested_archive_is_kept_as_a_file(tmp_path, target):
    archive = ZipBuilder().add("Broken.zip", b"PK\x03\x04 not really a zip").add("A.pes", b"a")

    result = _unpack(tmp_path, archive, target)

    assert _stored(result) == {"Broken.zip": "Broken.zip", "A.pes": "A.pes"}
    assert (target / "Broken.zip").read_bytes() == b"PK\x03\x04 not really a zip"


def test_nested_archive_with_damaged_entry_is_rolled_back_and_kept(tmp_path, target):
    nested_path = (
        ZipBuilder()
        .add("A.pes", b"fine")
        .add("B.pes", _noise(20_000))
        .build(tmp_path / "nested.zip")
    )
    data = bytearray(nested_path.read_bytes())
    second_entry = zipfile.ZipFile(nested_path).infolist()[1].header_offset
    data[second_entry + 200 : second_entry + 2000] = bytes(1800)
    archive = ZipBuilder().add("PES.zip", bytes(data)).add("C.pes", b"c")

    result = _unpack(tmp_path, archive, target)

    assert _stored(result) == {"PES.zip": "PES.zip", "C.pes": "C.pes"}
    assert _tree(target) == {"PES.zip", "C.pes"}


def _with_bad_checksum_on_last_entry(archive: ZipBuilder) -> bytes:
    data = bytearray(archive.to_bytes())
    last_directory_record = data.rfind(b"PK\x01\x02")
    data[last_directory_record + 16] ^= 0xFF
    return bytes(data)


def test_rolled_back_nested_archives_still_count_against_the_total(tmp_path, target):
    failing = _with_bad_checksum_on_last_entry(
        ZipBuilder().add("A.pes", bytes(1000)).add("B.pes", bytes(1000))
    )
    archive = ZipBuilder()
    for number in range(10):
        archive.add(f"Set{number}.zip", failing)

    _rejects(tmp_path, archive, target, "unpacked_too_large", max_total_bytes=5000)


def test_encrypted_nested_archive_is_kept_as_a_file(tmp_path, target):
    inner = ZipBuilder().add("A.pes", b"a").add_encrypted_flag("B.pes", b"b")
    result = _unpack(tmp_path, ZipBuilder().add_nested("PES.zip", inner), target)

    assert _stored(result) == {"PES.zip": "PES.zip"}


def test_nested_archive_with_invalid_utf8_name_is_kept_as_a_file(tmp_path, target):
    inner = ZipBuilder().add_raw_name(b"Bl\xe4tter.pes", b"x", utf8_flag=True)
    result = _unpack(tmp_path, ZipBuilder().add_nested("PES.zip", inner), target)

    assert _stored(result) == {"PES.zip": "PES.zip"}


def test_path_traversal_in_nested_archive_rejects_everything(tmp_path, target):
    inner = ZipBuilder().add("../../evil.txt", b"evil")

    _rejects(tmp_path, ZipBuilder().add_nested("PES.zip", inner), target, "unsafe_path")
    assert not (tmp_path / "evil.txt").exists()


def test_limits_inside_nested_archive_reject_everything(tmp_path, target):
    inner = ZipBuilder().add("zeros.pes", bytes(1024**2))
    archive = ZipBuilder().add_nested("PES.zip", inner)

    _rejects(
        tmp_path,
        archive,
        target,
        "suspicious_compression",
        max_compression_ratio=10,
        ratio_check_floor_bytes=1024,
    )


def test_names_differing_only_in_case_are_both_kept(tmp_path, target):
    result = _unpack(tmp_path, ZipBuilder().add("A.pes", b"upper").add("a.pes", b"lower"), target)

    assert [str(file.stored_path) for file in result.files] == ["A.pes", "a (2).pes"]
    assert (target / "A.pes").read_bytes() == b"upper"
    assert (target / "a (2).pes").read_bytes() == b"lower"


@pytest.mark.filterwarnings("ignore:Duplicate name")
def test_duplicate_names_are_numbered(tmp_path, target):
    archive = ZipBuilder().add("A.pes", b"1").add("A.pes", b"2").add("README", b"3")
    archive.add("readme", b"4").add("a.PES", b"5")

    result = _unpack(tmp_path, archive, target)

    assert [str(file.stored_path) for file in result.files] == [
        "A.pes",
        "A (2).pes",
        "README",
        "readme (2)",
        "a (3).PES",
    ]


def test_sanitized_names_that_collide_are_numbered(tmp_path, target):
    result = _unpack(tmp_path, ZipBuilder().add("x<y.pes", b"1").add("x?y.pes", b"2"), target)

    assert [str(file.stored_path) for file in result.files] == ["x_y.pes", "x_y (2).pes"]


def test_folders_differing_only_in_case_are_merged(tmp_path, target):
    archive = ZipBuilder().add("Sub/A.pes", b"a").add("SUB/B.pes", b"b").add("sub/a.pes", b"c")

    result = _unpack(tmp_path, archive, target)

    assert [str(file.stored_path) for file in result.files] == [
        "Sub/A.pes",
        "Sub/B.pes",
        "Sub/a (2).pes",
    ]


def test_file_and_folder_with_the_same_name_are_both_kept(tmp_path, target):
    archive = ZipBuilder().add("PES", b"file").add("pes/A.pes", b"a").add("Pes", b"file 2")

    result = _unpack(tmp_path, archive, target)

    assert [str(file.stored_path) for file in result.files] == [
        "PES",
        "pes (2)/A.pes",
        "Pes (3)",
    ]


def test_nested_folder_name_avoids_existing_names(tmp_path, target):
    archive = (
        ZipBuilder()
        .add("PES/readme.txt", b"outer")
        .add_nested("PES.zip", ZipBuilder().add("A.pes", b"a"))
        .add_nested("pes.zip", ZipBuilder().add("B.pes", b"b"))
    )

    result = _unpack(tmp_path, archive, target)

    assert _stored(result) == {
        "PES/readme.txt": "PES/readme.txt",
        "PES.zip/A.pes": "PES (2)/A.pes",
        "pes.zip/B.pes": "pes (3)/B.pes",
    }


def test_existing_files_in_the_target_are_refused(tmp_path, target):
    target.mkdir(parents=True)
    (target / "keep.txt").write_text("keep")

    with pytest.raises(ValueError):
        _unpack(tmp_path, ZipBuilder().add("A.pes", b"a"), target)

    assert (target / "keep.txt").read_text() == "keep"


def test_empty_existing_target_is_used(tmp_path, target):
    target.mkdir(parents=True)

    result = _unpack(tmp_path, ZipBuilder().add("A.pes", b"a"), target)

    assert _stored(result) == {"A.pes": "A.pes"}


def test_unexpected_errors_remove_the_target(tmp_path, target, monkeypatch):
    def fail(self, name, size, compressed_size):
        raise OSError("disk full")

    monkeypatch.setattr(UnpackBudget, "check_written_size", fail)

    with pytest.raises(OSError):
        _unpack(tmp_path, ZipBuilder().add("A.pes", b"a"), target)

    assert not target.exists()


_CENTRAL_HEADER = b"PK\x01\x02"
_END_RECORD = b"PK\x05\x06"
_CENTRAL_VERSION_NEEDED_OFFSET = 6
_CENTRAL_METHOD_OFFSET = 10
_END_ENTRY_COUNTS_OFFSET = 8
_UNSUPPORTED_METHODS = [zipfile.ZIP_BZIP2, zipfile.ZIP_LZMA, zipfile.ZIP_ZSTANDARD]


def _patch_central_headers(data: bytes, offset: int, value: bytes) -> bytes:
    patched = bytearray(data)
    start = patched.find(_CENTRAL_HEADER)
    while start >= 0:
        patched[start + offset : start + offset + len(value)] = value
        start = patched.find(_CENTRAL_HEADER, start + len(_CENTRAL_HEADER))
    return bytes(patched)


def _with_declared_entries(data: bytes, count: int) -> bytes:
    patched = bytearray(data)
    struct.pack_into(
        "<HH", patched, data.rfind(_END_RECORD) + _END_ENTRY_COUNTS_OFFSET, count, count
    )
    return bytes(patched)


def _write(tmp_path: Path, data: bytes) -> Path:
    path = tmp_path / "upload.zip"
    path.write_bytes(data)
    return path


def _rejects_bytes(tmp_path: Path, data: bytes, target: Path, code: str, **limits) -> IngestError:
    with pytest.raises(IngestError) as caught:
        unpack_zip(_write(tmp_path, data), target, IngestLimits(**limits))
    assert caught.value.code == code
    assert not target.exists()
    return caught.value


def _forbid_reading_entries(monkeypatch) -> None:
    def fail(*arguments):
        raise AssertionError("an entry was read")

    monkeypatch.setattr(UnpackBudget, "check_written_size", fail)


def _forbid_parsing_the_directory(monkeypatch) -> None:
    def fail(*arguments, **keywords):
        raise AssertionError("the central directory was parsed")

    monkeypatch.setattr(zipfile, "ZipFile", fail)


@pytest.mark.parametrize("method", _UNSUPPORTED_METHODS)
def test_unsupported_compression_rejects_before_reading_any_entry(
    tmp_path, target, monkeypatch, method
):
    data = ZipBuilder().add("A.pes", b"a").add("B.pes", b"b" * 100, compression=method).to_bytes()
    _forbid_reading_entries(monkeypatch)

    error = _rejects_bytes(tmp_path, data, target, "unsupported_compression")

    assert error.params == {"method": method}


@pytest.mark.parametrize("method", _UNSUPPORTED_METHODS)
def test_nested_archive_with_unsupported_compression_is_kept_as_a_file(tmp_path, target, method):
    inner = ZipBuilder().add("A.pes", b"a").add("B.pes", b"b" * 100, compression=method)
    archive = ZipBuilder().add_nested("PES.zip", inner).add("C.pes", b"c")

    result = _unpack(tmp_path, archive, target)

    assert _stored(result) == {"PES.zip": "PES.zip", "C.pes": "C.pes"}
    assert _tree(target) == {"PES.zip", "C.pes"}


def test_unknown_compression_method_is_unsupported(tmp_path, target):
    data = ZipBuilder().add("A.pes", b"a", compression=zipfile.ZIP_STORED).to_bytes()
    data = _patch_central_headers(data, _CENTRAL_METHOD_OFFSET, struct.pack("<H", 97))

    error = _rejects_bytes(tmp_path, data, target, "unsupported_compression")

    assert error.params == {"method": 97}


def test_stored_entries_are_unpacked(tmp_path, target):
    archive = ZipBuilder().add("A.pes", b"stored", compression=zipfile.ZIP_STORED)

    result = _unpack(tmp_path, archive, target)

    assert (target / "A.pes").read_bytes() == b"stored"
    assert result.files[0].size_bytes == 6


def _unknown_version(archive: ZipBuilder) -> bytes:
    return _patch_central_headers(archive.to_bytes(), _CENTRAL_VERSION_NEEDED_OFFSET, bytes([99]))


def test_unknown_zip_version_is_damaged(tmp_path, target):
    _rejects_bytes(
        tmp_path, _unknown_version(ZipBuilder().add("A.pes", b"a")), target, "damaged_zip"
    )


def test_nested_archive_with_unknown_zip_version_is_kept_as_a_file(tmp_path, target):
    inner = _unknown_version(ZipBuilder().add("A.pes", b"a"))
    archive = ZipBuilder().add("PES.zip", inner).add("C.pes", b"c")

    result = _unpack(tmp_path, archive, target)

    assert _stored(result) == {"PES.zip": "PES.zip", "C.pes": "C.pes"}
    assert (target / "PES.zip").read_bytes() == inner


def test_declared_entry_count_rejects_before_parsing(tmp_path, target, monkeypatch):
    data = _with_declared_entries(ZipBuilder().add("A.pes", b"a").to_bytes(), 60_000)
    path = _write(tmp_path, data)
    _forbid_parsing_the_directory(monkeypatch)

    with pytest.raises(IngestError) as caught:
        unpack_zip(path, target)

    assert caught.value.code == "too_many_files"
    assert not target.exists()


def test_declared_entry_count_counts_against_the_remaining_budget(tmp_path, target):
    inner = _with_declared_entries(ZipBuilder().add("A.pes", b"a").to_bytes(), 3)
    archive = ZipBuilder().add("PES.zip", inner).add("B.pes", b"b")

    _rejects(tmp_path, archive, target, "too_many_files", max_entries=4)


def test_declared_entry_count_in_nested_archive_rejects_everything(tmp_path, target):
    inner = _with_declared_entries(ZipBuilder().add("A.pes", b"a").to_bytes(), 60_000)

    _rejects(tmp_path, ZipBuilder().add("PES.zip", inner), target, "too_many_files")


def _oversized_directory() -> bytes:
    archive = ZipBuilder()
    for number in range(30):
        archive.add(f"{number:02}.pes", b"x")
    return _with_declared_entries(archive.to_bytes(), 1)


def test_oversized_central_directory_is_damaged_before_parsing(tmp_path, target, monkeypatch):
    path = _write(tmp_path, _oversized_directory())
    _forbid_parsing_the_directory(monkeypatch)

    with pytest.raises(IngestError) as caught:
        unpack_zip(path, target)

    assert caught.value.code == "damaged_zip"
    assert not target.exists()


def test_nested_archive_with_oversized_central_directory_is_kept_as_a_file(tmp_path, target):
    archive = ZipBuilder().add("PES.zip", _oversized_directory())

    result = _unpack(tmp_path, archive, target)

    assert _stored(result) == {"PES.zip": "PES.zip"}


def test_empty_entry(tmp_path, target):
    result = _unpack(tmp_path, ZipBuilder().add("empty.pes", b""), target)

    assert [(f.stored_path, f.size_bytes, f.sha256) for f in result.files] == [
        (PurePosixPath("empty.pes"), 0, hashlib.sha256(b"").hexdigest())
    ]
    assert (target / "empty.pes").read_bytes() == b""


def test_empty_archive(tmp_path, target):
    result = _unpack(tmp_path, ZipBuilder(), target)

    assert result == UnpackResult(files=(), skipped_system_files=0)
    assert target.is_dir()
    assert not any(target.iterdir())


_END_DIRECTORY_OFFSET_OFFSET = 16


def _with_directory_offset_shifted(data: bytes, shift: int) -> bytes:
    patched = bytearray(data)
    position = data.rfind(_END_RECORD) + _END_DIRECTORY_OFFSET_OFFSET
    struct.pack_into("<L", patched, position, struct.unpack_from("<L", data, position)[0] + shift)
    return bytes(patched)


def _minimal_records_archive(declared: int, records: int) -> bytes:
    record = bytearray(46)
    record[:4] = _CENTRAL_HEADER
    struct.pack_into("<H", record, 28, 1)
    directory = (bytes(record) + b"A") * records
    end = struct.pack("<4s4H2LH", _END_RECORD, 0, 0, declared, declared, len(directory), 0, 0)
    return directory + end


def test_directory_offset_beyond_its_position_is_damaged(tmp_path, target):
    data = _with_directory_offset_shifted(ZipBuilder().add("A.pes", b"a").to_bytes(), 100)

    _rejects_bytes(tmp_path, data, target, "damaged_zip")


def test_nested_archive_with_shifted_directory_offset_is_kept_as_a_file(tmp_path, target):
    inner = _with_directory_offset_shifted(ZipBuilder().add("A.pes", b"a").to_bytes(), 100)
    archive = ZipBuilder().add("PES.zip", inner).add("C.pes", b"c")

    result = _unpack(tmp_path, archive, target)

    assert _stored(result) == {"PES.zip": "PES.zip", "C.pes": "C.pes"}


def test_counted_records_reject_before_parsing_with_little_memory(tmp_path, target, monkeypatch):
    path = _write(tmp_path, _minimal_records_archive(declared=10_000, records=227_000))
    _forbid_parsing_the_directory(monkeypatch)

    tracemalloc.start()
    try:
        with pytest.raises(IngestError) as caught:
            unpack_zip(path, target)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    assert caught.value.code == "too_many_files"
    assert peak < 16 * 1024**2
    assert not target.exists()


def test_counted_records_beyond_the_declared_count_reject_before_parsing(
    tmp_path, target, monkeypatch
):
    archive = ZipBuilder()
    for number in range(8):
        archive.add(f"{number}.pes", b"x")
    path = _write(tmp_path, _with_declared_entries(archive.to_bytes(), 2))
    _forbid_parsing_the_directory(monkeypatch)

    with pytest.raises(IngestError) as caught:
        unpack_zip(path, target, IngestLimits(max_entries=5))

    assert caught.value.code == "too_many_files"


def _malformed_directory() -> bytes:
    data = bytearray(ZipBuilder().add("A.pes", b"a").add("B.pes", b"b").to_bytes())
    second_record = data.rfind(_CENTRAL_HEADER)
    data[second_record : second_record + 4] = b"XXXX"
    return bytes(data)


def test_malformed_directory_record_is_damaged_before_parsing(tmp_path, target, monkeypatch):
    path = _write(tmp_path, _malformed_directory())
    _forbid_parsing_the_directory(monkeypatch)

    with pytest.raises(IngestError) as caught:
        unpack_zip(path, target)

    assert caught.value.code == "damaged_zip"


def test_nested_archive_with_malformed_directory_record_is_kept_as_a_file(tmp_path, target):
    result = _unpack(tmp_path, ZipBuilder().add("PES.zip", _malformed_directory()), target)

    assert _stored(result) == {"PES.zip": "PES.zip"}


def _with_repeated_directory_record(data: bytes, copies: int) -> bytes:
    record_start = data.rfind(_CENTRAL_HEADER)
    end_start = data.rfind(_END_RECORD)
    record = data[record_start:end_start]
    end = bytearray(data[end_start:])
    struct.pack_into("<HHL", end, _END_ENTRY_COUNTS_OFFSET, copies, copies, len(record) * copies)
    return data[:record_start] + record * copies + bytes(end)


def test_entries_sharing_a_local_header_are_damaged(tmp_path, target, monkeypatch):
    data = _with_repeated_directory_record(ZipBuilder().add("A.pes", bytes(1000)).to_bytes(), 100)
    _forbid_reading_entries(monkeypatch)

    _rejects_bytes(tmp_path, data, target, "damaged_zip")


def test_nested_archive_with_entries_sharing_a_local_header_is_kept_as_a_file(tmp_path, target):
    inner = _with_repeated_directory_record(ZipBuilder().add("A.pes", bytes(1000)).to_bytes(), 3)
    archive = ZipBuilder().add("PES.zip", inner).add("C.pes", b"c")

    result = _unpack(tmp_path, archive, target)

    assert _stored(result) == {"PES.zip": "PES.zip", "C.pes": "C.pes"}
    assert _tree(target) == {"PES.zip", "C.pes"}


def test_plain_folder_after_a_nested_archive_of_the_same_name_gets_its_own_folder(tmp_path, target):
    archive = (
        ZipBuilder()
        .add_nested("PES.zip", ZipBuilder().add("A.pes", b"nested"))
        .add("PES/A.pes", b"plain")
        .add("PES/B.pes", b"plain too")
    )

    result = _unpack(tmp_path, archive, target)

    assert _stored(result) == {
        "PES.zip/A.pes": "PES/A.pes",
        "PES/A.pes": "PES (2)/A.pes",
        "PES/B.pes": "PES (2)/B.pes",
    }


def test_nested_archive_after_a_plain_folder_of_the_same_name_gets_its_own_folder(tmp_path, target):
    archive = (
        ZipBuilder()
        .add("PES/A.pes", b"plain")
        .add_nested("PES.zip", ZipBuilder().add("A.pes", b"nested"))
    )

    result = _unpack(tmp_path, archive, target)

    assert _stored(result) == {
        "PES/A.pes": "PES/A.pes",
        "PES.zip/A.pes": "PES (2)/A.pes",
    }


def _unsafe_path_name(tmp_path: Path, archive: ZipBuilder, target: Path) -> str:
    with pytest.raises(IngestError) as caught:
        _unpack(tmp_path, archive, target)
    assert caught.value.code == "unsafe_path"
    return caught.value.params["name"]


def test_unsafe_path_names_include_the_nested_archive(tmp_path, target):
    inner = ZipBuilder().add("A.pes", b"a").add("../evil.pes", b"x")

    name = _unsafe_path_name(tmp_path, ZipBuilder().add_nested("PES.zip", inner), target)

    assert name == "PES.zip/../evil.pes"


def test_unsafe_path_names_are_shortened_and_free_of_control_characters(tmp_path, target):
    archive = ZipBuilder().add("../" + "x\x01\x1b" * 300, b"x")

    name = _unsafe_path_name(tmp_path, archive, target)

    assert len(name) == 200
    assert name.startswith("../x_")
    assert all(character.isprintable() for character in name)


def test_names_of_other_errors_are_shortened_too(tmp_path, target):
    long_name = "n" * 1000 + ".pes"
    archive = ZipBuilder().add(long_name, _noise(200))

    with pytest.raises(IngestError) as caught:
        _unpack(tmp_path, archive, target, max_file_bytes=100)

    assert caught.value.code == "file_too_large"
    assert len(caught.value.params["name"]) == 200


class _Stop(Exception):
    pass


def test_checkpoint_runs_before_every_entry_and_can_stop_the_unpacking(tmp_path, target):
    archive = ZipBuilder().add("a.pes", b"a").add("b.pes", b"b").add("c.pes", b"c")
    calls = []

    def stop_at_the_third_entry() -> None:
        calls.append(sorted(_tree(target)))
        if len(calls) == 3:
            raise _Stop

    with pytest.raises(_Stop):
        unpack_zip(
            archive.build(tmp_path / "upload.zip"), target, checkpoint=stop_at_the_third_entry
        )

    assert calls == [[], ["a.pes"], ["a.pes", "b.pes"]]
    assert not target.exists()


def test_checkpoint_runs_for_entries_of_nested_archives(tmp_path, target):
    inner = ZipBuilder().add("x.pes", b"x").add("y.pes", b"y")
    archive = ZipBuilder().add("inner.zip", inner.to_bytes()).add("z.pes", b"z")
    calls = []

    unpack_zip(archive.build(tmp_path / "upload.zip"), target, checkpoint=lambda: calls.append(1))

    assert len(calls) == 4
