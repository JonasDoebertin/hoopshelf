import io
import struct
import zipfile

import pytest
from builders.zips import ZipBuilder

from hoopshelf.ingest.directory import (
    MAX_DIRECTORY_BYTES_PER_ENTRY,
    CentralDirectory,
    read_central_directory,
)

_ZIP64_END_SIGNATURE = b"PK\x06\x06"
_ZIP64_TOTAL_ENTRIES_OFFSET = 32


def _three_entries() -> ZipBuilder:
    return ZipBuilder().add("A.pes", b"a").add("B.pes", b"b").add("sub/C.pes", b"c")


def _read(data: bytes) -> CentralDirectory | None:
    return read_central_directory(io.BytesIO(data))


def _expected_size() -> int:
    return sum(46 + len(name) for name in ("A.pes", "B.pes", "sub/C.pes"))


def test_reads_count_and_size_from_the_end_record():
    assert _read(_three_entries().to_bytes()) == CentralDirectory(3, _expected_size())


def test_patched_count_is_returned_as_declared():
    data = bytearray(_three_entries().to_bytes())
    struct.pack_into("<HH", data, len(data) - 22 + 8, 60_000, 60_000)

    assert _read(bytes(data)).entry_count == 60_000


def test_finds_the_end_record_before_an_archive_comment():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("A.pes", b"a")
        archive.comment = b"PK comment " * 100

    assert _read(buffer.getvalue()) == CentralDirectory(1, 46 + len("A.pes"))


@pytest.mark.parametrize("data", [b"", b"PK", b"This is a text file.\n" * 10])
def test_returns_none_without_an_end_record(data):
    assert _read(data) is None


def test_reads_zip64_records(monkeypatch):
    monkeypatch.setattr(zipfile, "ZIP_FILECOUNT_LIMIT", 1)
    data = bytearray(_three_entries().to_bytes())
    monkeypatch.undo()
    record = data.rfind(_ZIP64_END_SIGNATURE)
    assert record >= 0
    assert _read(bytes(data)) == CentralDirectory(3, _expected_size())

    struct.pack_into("<Q", data, record + _ZIP64_TOTAL_ENTRIES_OFFSET, 1_000_000)

    assert _read(bytes(data)).entry_count == 1_000_000


def test_zip64_locator_without_record_gives_none(monkeypatch):
    monkeypatch.setattr(zipfile, "ZIP_FILECOUNT_LIMIT", 1)
    data = bytearray(_three_entries().to_bytes())
    monkeypatch.undo()
    record = data.rfind(_ZIP64_END_SIGNATURE)
    data[record : record + 4] = b"XXXX"

    assert _read(bytes(data)) is None


def test_size_bound_per_declared_entry():
    assert MAX_DIRECTORY_BYTES_PER_ENTRY == 46 + 1024
    assert not CentralDirectory(2, 2 * MAX_DIRECTORY_BYTES_PER_ENTRY).is_oversized
    assert CentralDirectory(2, 2 * MAX_DIRECTORY_BYTES_PER_ENTRY + 1).is_oversized
    assert not CentralDirectory(0, 0).is_oversized
    assert CentralDirectory(0, 46).is_oversized
