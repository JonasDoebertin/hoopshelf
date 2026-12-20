import io
import struct
import zipfile

import pytest
from builders.zips import ZipBuilder

from hoopshelf.ingest.directory import (
    MAX_DIRECTORY_BYTES_PER_ENTRY,
    CentralDirectory,
    MalformedDirectory,
    count_directory_records,
    read_central_directory,
)

_END_RECORD_BYTES = 22
_ZIP64_END_SIGNATURE = b"PK\x06\x06"
_ZIP64_TOTAL_ENTRIES_OFFSET = 32
_NAMES = ("A.pes", "B.pes", "sub/C.pes")
_DIRECTORY_BYTES = sum(46 + len(name) for name in _NAMES)


def _three_entries() -> bytes:
    archive = ZipBuilder()
    for name in _NAMES:
        archive.add(name, b"x")
    return archive.to_bytes()


def _zip64_three_entries(monkeypatch) -> bytearray:
    monkeypatch.setattr(zipfile, "ZIP_FILECOUNT_LIMIT", 1)
    data = bytearray(_three_entries())
    monkeypatch.undo()
    return data


def _read(data: bytes) -> CentralDirectory | None:
    return read_central_directory(io.BytesIO(data))


def _directory_bytes(data: bytes) -> bytes:
    directory = _read(data)
    return data[directory.start_offset : directory.start_offset + directory.size_bytes]


def _record(name: bytes = b"A", extra: bytes = b"", comment: bytes = b"") -> bytes:
    header = bytearray(46)
    header[:4] = b"PK\x01\x02"
    struct.pack_into("<3H", header, 28, len(name), len(extra), len(comment))
    return bytes(header) + name + extra + comment


def test_reads_count_size_and_start_from_the_end_record():
    data = _three_entries()
    start = len(data) - _END_RECORD_BYTES - _DIRECTORY_BYTES

    assert _read(data) == CentralDirectory(3, _DIRECTORY_BYTES, start)


def test_patched_count_is_returned_as_declared():
    data = bytearray(_three_entries())
    struct.pack_into("<HH", data, len(data) - _END_RECORD_BYTES + 8, 60_000, 60_000)

    assert _read(bytes(data)).entry_count == 60_000


def test_start_follows_prepended_data_like_zipfile():
    data = b"prepended " * 7 + _three_entries()

    directory = _read(data)

    assert directory.start_offset == zipfile.ZipFile(io.BytesIO(data)).start_dir
    assert count_directory_records(_directory_bytes(data), stop_after=10) == 3


def test_finds_the_end_record_before_an_archive_comment():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("A.pes", b"a")
        archive.comment = b"PK comment " * 100
    data = buffer.getvalue()

    directory = _read(data)

    assert (directory.entry_count, directory.size_bytes) == (1, 46 + len("A.pes"))
    assert directory.start_offset == zipfile.ZipFile(io.BytesIO(data)).start_dir


@pytest.mark.parametrize("data", [b"", b"PK", b"This is a text file.\n" * 10])
def test_returns_none_without_an_end_record(data):
    assert _read(data) is None


def test_reads_zip64_records(monkeypatch):
    data = _zip64_three_entries(monkeypatch)
    record = data.rfind(_ZIP64_END_SIGNATURE)
    assert record >= 0
    assert _read(bytes(data)) == CentralDirectory(3, _DIRECTORY_BYTES, record - _DIRECTORY_BYTES)
    assert _read(bytes(data)).start_offset == zipfile.ZipFile(io.BytesIO(bytes(data))).start_dir

    struct.pack_into("<Q", data, record + _ZIP64_TOTAL_ENTRIES_OFFSET, 1_000_000)

    assert _read(bytes(data)).entry_count == 1_000_000


def test_zip64_locator_without_record_gives_none(monkeypatch):
    data = _zip64_three_entries(monkeypatch)
    record = data.rfind(_ZIP64_END_SIGNATURE)
    data[record : record + 4] = b"XXXX"

    assert _read(bytes(data)) is None


def test_size_bound_per_declared_entry():
    assert MAX_DIRECTORY_BYTES_PER_ENTRY == 46 + 1024
    assert not CentralDirectory(2, 2 * MAX_DIRECTORY_BYTES_PER_ENTRY, 0).is_oversized
    assert CentralDirectory(2, 2 * MAX_DIRECTORY_BYTES_PER_ENTRY + 1, 0).is_oversized
    assert not CentralDirectory(0, 0, 0).is_oversized
    assert CentralDirectory(0, 46, 0).is_oversized


def test_counts_the_records_of_a_real_archive():
    assert count_directory_records(_directory_bytes(_three_entries()), stop_after=10) == 3


def test_counts_records_with_names_extras_and_comments():
    directory = _record(b"A.pes") + _record(b"B", extra=b"\x00" * 9, comment=b"note") + _record()

    assert count_directory_records(directory, stop_after=10) == 3


def test_empty_directory_has_no_records():
    assert count_directory_records(b"", stop_after=0) == 0


@pytest.mark.parametrize(("stop_after", "expected"), [(0, 1), (2, 3), (4, 5), (5, 5), (6, 5)])
def test_counting_stops_once_the_count_exceeds_the_limit(stop_after, expected):
    assert count_directory_records(_record() * 5, stop_after) == expected


def test_counting_stops_without_reading_the_rest():
    directory = _record() * 3 + b"garbage that is never inspected"

    assert count_directory_records(directory, stop_after=2) == 3


@pytest.mark.parametrize(
    "directory",
    [
        _record()[:45],
        _record() + b"PK\x01\x02",
        b"XX" + _record()[2:],
        _record() + b"PK\x05\x06" + bytes(42),
        _record(b"A", comment=b"note")[:-1],
    ],
    ids=["short", "truncated-second", "no-signature", "other-signature", "runs-past"],
)
def test_malformed_records_are_rejected(directory):
    with pytest.raises(MalformedDirectory):
        count_directory_records(directory, stop_after=10)
