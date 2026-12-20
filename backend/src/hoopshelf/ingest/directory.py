"""Read the declared size of a ZIP central directory without parsing it.

The record lookup mirrors CPython's zipfile, so the values found here are the ones
zipfile.ZipFile would use when it reads the whole central directory into memory.
"""

import io
import struct
from dataclasses import dataclass
from typing import BinaryIO

MAX_DIRECTORY_BYTES_PER_ENTRY = 46 + 1024

_END_RECORD = struct.Struct("<4s4H2LH")
_END_SIGNATURE = b"PK\x05\x06"
_MAX_COMMENT_BYTES = 0xFFFF
_ZIP64_LOCATOR = struct.Struct("<4sLQL")
_ZIP64_LOCATOR_SIGNATURE = b"PK\x06\x07"
_ZIP64_END_RECORD = struct.Struct("<4sQ2H2L4Q")
_ZIP64_END_SIGNATURE = b"PK\x06\x06"


@dataclass(frozen=True)
class CentralDirectory:
    entry_count: int
    size_bytes: int

    @property
    def is_oversized(self) -> bool:
        return self.size_bytes > self.entry_count * MAX_DIRECTORY_BYTES_PER_ENTRY


def read_central_directory(file: BinaryIO) -> CentralDirectory | None:
    """Return the declared entry count and size, or None when no end record is found."""
    end_offset = _find_end_record(file)
    if end_offset is None:
        return None
    if _has_zip64_locator(file, end_offset):
        return _read_zip64_record(file, end_offset)
    file.seek(end_offset)
    fields = _END_RECORD.unpack(file.read(_END_RECORD.size))
    return CentralDirectory(entry_count=fields[4], size_bytes=fields[5])


def _find_end_record(file: BinaryIO) -> int | None:
    file_size = file.seek(0, io.SEEK_END)
    if file_size < _END_RECORD.size:
        return None
    file.seek(file_size - _END_RECORD.size)
    tail = file.read(_END_RECORD.size)
    if tail.startswith(_END_SIGNATURE) and tail.endswith(b"\x00\x00"):
        return file_size - _END_RECORD.size
    search_start = max(file_size - _MAX_COMMENT_BYTES - _END_RECORD.size, 0)
    file.seek(search_start)
    window = file.read()
    found = window.rfind(_END_SIGNATURE)
    if found < 0 or len(window) - found < _END_RECORD.size:
        return None
    return search_start + found


def _has_zip64_locator(file: BinaryIO, end_offset: int) -> bool:
    locator_offset = end_offset - _ZIP64_LOCATOR.size
    if locator_offset < 0:
        return False
    file.seek(locator_offset)
    return file.read(len(_ZIP64_LOCATOR_SIGNATURE)) == _ZIP64_LOCATOR_SIGNATURE


def _read_zip64_record(file: BinaryIO, end_offset: int) -> CentralDirectory | None:
    locator_offset = end_offset - _ZIP64_LOCATOR.size
    file.seek(locator_offset)
    record_offset = _ZIP64_LOCATOR.unpack(file.read(_ZIP64_LOCATOR.size))[2]
    adjacent_offset = locator_offset - _ZIP64_END_RECORD.size
    for offset in (record_offset, adjacent_offset):
        if 0 <= offset <= adjacent_offset:
            file.seek(offset)
            data = file.read(_ZIP64_END_RECORD.size)
            if data.startswith(_ZIP64_END_SIGNATURE) and len(data) == _ZIP64_END_RECORD.size:
                fields = _ZIP64_END_RECORD.unpack(data)
                return CentralDirectory(entry_count=fields[7], size_bytes=fields[8])
    return None
