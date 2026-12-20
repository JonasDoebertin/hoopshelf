import io
import stat
import zipfile
from dataclasses import dataclass
from pathlib import Path

_UTF8_FLAG = 0x800
_ENCRYPTED_FLAG = 0x1


class _Entry(zipfile.ZipInfo):
    """ZipInfo that writes its file name and general purpose flags exactly as given."""

    raw_name: bytes
    extra_flags: int

    def _encodeFilenameFlags(self) -> tuple[bytes, int]:
        return self.raw_name, self.extra_flags


@dataclass
class _Pending:
    entry: _Entry
    data: bytes


class ZipBuilder:
    def __init__(self) -> None:
        self._pending: list[_Pending] = []

    def add(self, name: str, data: bytes, compression: int = zipfile.ZIP_DEFLATED) -> ZipBuilder:
        flags = _UTF8_FLAG if not name.isascii() else 0
        return self._append(name.encode("utf-8"), data, flags, compression)

    def add_raw_name(self, raw: bytes, data: bytes, utf8_flag: bool = False) -> ZipBuilder:
        return self._append(raw, data, _UTF8_FLAG if utf8_flag else 0)

    def add_nested(self, name: str, inner: ZipBuilder) -> ZipBuilder:
        return self.add(name, inner.to_bytes())

    def add_symlink(self, name: str, target: str) -> ZipBuilder:
        self.add(name, target.encode("utf-8"))
        self._pending[-1].entry.external_attr = (stat.S_IFLNK | 0o777) << 16
        return self

    def add_encrypted_flag(self, name: str, data: bytes) -> ZipBuilder:
        return self._append(name.encode("utf-8"), data, _ENCRYPTED_FLAG)

    def to_bytes(self) -> bytes:
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            for pending in self._pending:
                archive.writestr(pending.entry, pending.data)
        return buffer.getvalue()

    def build(self, path: Path) -> Path:
        path.write_bytes(self.to_bytes())
        return path

    def _append(
        self, raw_name: bytes, data: bytes, flags: int, compression: int = zipfile.ZIP_DEFLATED
    ) -> ZipBuilder:
        entry = _Entry(raw_name.decode("latin-1"), date_time=(2026, 1, 1, 0, 0, 0))
        entry.raw_name = raw_name
        entry.extra_flags = flags
        entry.compress_type = compression
        entry.external_attr = 0o644 << 16
        self._pending.append(_Pending(entry, data))
        return self
