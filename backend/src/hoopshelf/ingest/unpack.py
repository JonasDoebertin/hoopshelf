import errno
import hashlib
import re
import shutil
import stat
import zipfile
import zlib
from collections import defaultdict
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import BinaryIO

from hoopshelf.ingest.directory import (
    MalformedDirectory,
    count_directory_records,
    read_central_directory,
)
from hoopshelf.ingest.errors import IngestError
from hoopshelf.ingest.limits import IngestLimits, UnpackBudget
from hoopshelf.ingest.zipnames import (
    UnsafePath,
    decode_zip_name,
    is_system_file,
    numbered_component,
    raw_name,
    safe_relative_path,
    sanitize_component,
)

CHUNK_BYTES = 64 * 1024

_UTF8_FLAG = 0x800
_ENCRYPTED_FLAG = 0x1
_ZIP_SIGNATURE = b"PK"
_ARCHIVE_SUFFIX = ".zip"
_PATH_SEPARATORS = re.compile(r"[\\/]")
_OPEN_ERRORS = (zipfile.BadZipFile, UnicodeDecodeError, ValueError, EOFError, NotImplementedError)
_READ_ERRORS = (zipfile.BadZipFile, zlib.error, EOFError, ValueError, NotImplementedError)
_SUPPORTED_COMPRESSION = frozenset({zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED})
_NOT_EXPANDABLE = frozenset(
    {"not_a_zip", "damaged_zip", "encrypted_zip", "unsupported_compression"}
)
_DEFAULT_LIMITS = IngestLimits()


@dataclass(frozen=True)
class UnpackedFile:
    original_path: str
    stored_path: PurePosixPath
    size_bytes: int
    sha256: str


@dataclass(frozen=True)
class UnpackResult:
    files: tuple[UnpackedFile, ...]
    skipped_system_files: int


def unpack_zip(
    zip_path: Path,
    target_dir: Path,
    limits: IngestLimits = _DEFAULT_LIMITS,
    checkpoint: Callable[[], None] | None = None,
) -> UnpackResult:
    """Unpack an untrusted archive into target_dir, which is removed again on any error.

    checkpoint runs before every entry; whatever it raises stops the unpacking.
    """
    _require_empty_target(target_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    try:
        return _Unpacker(target_dir, limits, checkpoint or _keep_going).unpack(zip_path)
    except BaseException:
        shutil.rmtree(target_dir, ignore_errors=True)
        raise


def _keep_going() -> None:
    pass


def _require_empty_target(target_dir: Path) -> None:
    if target_dir.exists() and any(target_dir.iterdir()):
        raise ValueError(f"Target folder is not empty: {target_dir}")


@dataclass(frozen=True)
class _Scope:
    depth: int
    original_prefix: str
    folder: PurePosixPath

    def original_path(self, relative: PurePosixPath | str) -> str:
        if not self.original_prefix:
            return str(relative)
        return f"{self.original_prefix}/{relative}"


@dataclass(frozen=True)
class _RollbackPoint:
    file_count: int
    skipped_system_files: int


class _Unpacker:
    def __init__(
        self, target_dir: Path, limits: IngestLimits, checkpoint: Callable[[], None]
    ) -> None:
        self._root = target_dir.resolve()
        self._checkpoint = checkpoint
        self._budget = UnpackBudget(limits)
        self._names = _FolderNames()
        self._files: list[UnpackedFile] = []
        self._skipped_system_files = 0

    def unpack(self, zip_path: Path) -> UnpackResult:
        with _open_archive(zip_path, self._budget) as archive:
            self._unpack_archive(archive, _Scope(1, "", PurePosixPath()))
        return UnpackResult(tuple(self._files), self._skipped_system_files)

    def _unpack_archive(self, archive: zipfile.ZipFile, scope: _Scope) -> None:
        entries = archive.infolist()
        self._budget.count_entries(len(entries))
        _reject_encrypted(entries)
        _reject_unsupported_compression(entries)
        _reject_offsets_before_the_archive(entries)
        _reject_shared_local_headers(entries)
        for info in entries:
            self._unpack_entry(archive, info, scope)

    def _unpack_entry(self, archive: zipfile.ZipFile, info: zipfile.ZipInfo, scope: _Scope) -> None:
        self._checkpoint()
        name = _entry_name(info)
        if _is_directory(name):
            _reject_parent_references(name, scope.original_path(name))
            return
        relative = _relative_path(name, scope.original_path(name))
        if _is_symlink(info):
            return
        sanitized = PurePosixPath(*(sanitize_component(part) for part in relative.parts))
        if is_system_file(relative) or is_system_file(sanitized):
            self._skipped_system_files += 1
            return
        unpacked = self._write_entry(
            archive, info, scope.original_path(relative), scope.folder, sanitized
        )
        if self._should_expand(unpacked, scope.depth + 1):
            self._expand_or_keep(unpacked, sanitized.stem, scope.depth + 1)
        else:
            self._files.append(unpacked)

    def _write_entry(
        self,
        archive: zipfile.ZipFile,
        info: zipfile.ZipInfo,
        original_path: str,
        base: PurePosixPath,
        relative: PurePosixPath,
    ) -> UnpackedFile:
        self._budget.check_declared_size(original_path, info.file_size, info.compress_size)
        stored_path = self._names.claim_file(base, relative)
        destination = self._destination(stored_path, original_path)
        size, sha256 = self._copy(archive, info, original_path, destination)
        self._budget.add_to_disk(size)
        return UnpackedFile(original_path, stored_path, size, sha256)

    def _copy(
        self,
        archive: zipfile.ZipFile,
        info: zipfile.ZipInfo,
        original_path: str,
        destination: Path,
    ) -> tuple[int, str]:
        digest = hashlib.sha256()
        written = 0
        try:
            with (
                _open_entry(archive, info, original_path) as source,
                _create_file(destination, original_path) as sink,
            ):
                for chunk in _chunks(source, original_path):
                    written += len(chunk)
                    self._budget.check_written_size(original_path, written, info.compress_size)
                    sink.write(chunk)
                    digest.update(chunk)
        except BaseException:
            self._budget.discard_written(written)
            raise
        return written, digest.hexdigest()

    def _destination(self, stored_path: PurePosixPath, original_path: str) -> Path:
        destination = self._root.joinpath(*stored_path.parts)
        if not destination.resolve().is_relative_to(self._root):
            raise IngestError("unsafe_path", {"name": original_path})
        return destination

    def _should_expand(self, unpacked: UnpackedFile, nested_depth: int) -> bool:
        if unpacked.stored_path.suffix.lower() != _ARCHIVE_SUFFIX:
            return False
        return self._budget.admit_nested_archive(nested_depth)

    def _expand_or_keep(self, nested: UnpackedFile, archive_stem: str, depth: int) -> None:
        folder_name = sanitize_component(archive_stem)
        folder = self._names.claim_new_folder(nested.stored_path.parent, folder_name)
        archive_path = self._destination(nested.stored_path, nested.original_path)
        rollback_point = _RollbackPoint(len(self._files), self._skipped_system_files)
        try:
            with _open_archive(archive_path, self._budget) as archive:
                self._unpack_archive(archive, _Scope(depth, nested.original_path, folder))
        except IngestError as error:
            if error.code not in _NOT_EXPANDABLE:
                raise
            self._roll_back(folder, nested.original_path, rollback_point)
            self._files.append(nested)
            return
        archive_path.unlink()
        self._names.release(nested.stored_path)
        self._budget.remove_from_disk(nested.size_bytes)

    def _roll_back(
        self, folder: PurePosixPath, original_path: str, rollback_point: _RollbackPoint
    ) -> None:
        removed = self._files[rollback_point.file_count :]
        del self._files[rollback_point.file_count :]
        self._skipped_system_files = rollback_point.skipped_system_files
        rolled_back_bytes = sum(file.size_bytes for file in removed)
        self._budget.remove_from_disk(rolled_back_bytes)
        self._budget.discard_written(rolled_back_bytes)
        shutil.rmtree(self._destination(folder, original_path), ignore_errors=True)
        self._names.forget_folder(folder)


class _FolderNames:
    """Names in use per stored folder, compared without case so no file overwrites another.

    Folders of nested archives are never shared with plain entries of the same name.
    """

    def __init__(self) -> None:
        self._taken: defaultdict[PurePosixPath, set[str]] = defaultdict(set)
        self._entry_folders: defaultdict[PurePosixPath, dict[str, str]] = defaultdict(dict)

    def claim_file(self, base: PurePosixPath, relative: PurePosixPath) -> PurePosixPath:
        folder = base
        for part in relative.parent.parts:
            folder = folder / self._enter_folder(folder, part)
        return folder / self._claim(folder, relative.name)

    def claim_new_folder(self, parent: PurePosixPath, name: str) -> PurePosixPath:
        return parent / self._claim(parent, name)

    def release(self, path: PurePosixPath) -> None:
        self._taken[path.parent].discard(path.name.casefold())

    def forget_folder(self, folder: PurePosixPath) -> None:
        self.release(folder)
        for registry in (self._taken, self._entry_folders):
            for known in [known for known in registry if known.is_relative_to(folder)]:
                del registry[known]

    def _enter_folder(self, parent: PurePosixPath, name: str) -> str:
        entry_folders = self._entry_folders[parent]
        if name.casefold() not in entry_folders:
            entry_folders[name.casefold()] = self._claim(parent, name)
        return entry_folders[name.casefold()]

    def _claim(self, parent: PurePosixPath, name: str) -> str:
        taken = self._taken[parent]
        candidate = name
        number = 1
        while candidate.casefold() in taken:
            number += 1
            candidate = numbered_component(name, number)
        taken.add(candidate.casefold())
        return candidate


def _open_archive(path: Path, budget: UnpackBudget) -> zipfile.ZipFile:
    _check_central_directory(path, budget)
    try:
        return zipfile.ZipFile(path)
    except _OPEN_ERRORS as error:
        code = "damaged_zip" if _starts_like_zip(path) else "not_a_zip"
        raise IngestError(code) from error


def _check_central_directory(path: Path, budget: UnpackBudget) -> None:
    with path.open("rb") as file:
        directory = read_central_directory(file)
        if directory is None:
            return
        budget.check_new_entries(directory.entry_count)
        if directory.is_oversized or directory.start_offset < 0:
            raise IngestError("damaged_zip")
        file.seek(directory.start_offset)
        records = file.read(directory.size_bytes)
    try:
        budget.check_new_entries(count_directory_records(records, budget.remaining_entries))
    except MalformedDirectory as error:
        raise IngestError("damaged_zip") from error


def _starts_like_zip(path: Path) -> bool:
    with path.open("rb") as file:
        return file.read(len(_ZIP_SIGNATURE)) == _ZIP_SIGNATURE


def _reject_encrypted(entries: list[zipfile.ZipInfo]) -> None:
    if any(info.flag_bits & _ENCRYPTED_FLAG for info in entries):
        raise IngestError("encrypted_zip")


def _reject_unsupported_compression(entries: list[zipfile.ZipInfo]) -> None:
    for info in entries:
        if info.compress_type not in _SUPPORTED_COMPRESSION:
            raise IngestError("unsupported_compression", {"method": info.compress_type})


def _reject_offsets_before_the_archive(entries: list[zipfile.ZipInfo]) -> None:
    if any(info.header_offset < 0 for info in entries):
        raise IngestError("damaged_zip")


def _reject_shared_local_headers(entries: list[zipfile.ZipInfo]) -> None:
    if len({info.header_offset for info in entries}) != len(entries):
        raise IngestError("damaged_zip")


def _entry_name(info: zipfile.ZipInfo) -> str:
    try:
        return decode_zip_name(raw_name(info), bool(info.flag_bits & _UTF8_FLAG))
    except UnsafePath as error:
        raise IngestError("damaged_zip") from error


def _is_directory(name: str) -> bool:
    return name.endswith(("/", "\\"))


def _reject_parent_references(name: str, original_path: str) -> None:
    if ".." in _PATH_SEPARATORS.split(name):
        raise IngestError("unsafe_path", {"name": original_path})


def _relative_path(name: str, original_path: str) -> PurePosixPath:
    try:
        return safe_relative_path(name)
    except UnsafePath as error:
        raise IngestError("unsafe_path", {"name": original_path}) from error


def _is_symlink(info: zipfile.ZipInfo) -> bool:
    return stat.S_ISLNK(info.external_attr >> 16)


def _open_entry(archive: zipfile.ZipFile, info: zipfile.ZipInfo, original_path: str) -> BinaryIO:
    try:
        return archive.open(info)
    except _READ_ERRORS as error:
        raise IngestError("damaged_zip", {"name": original_path}) from error


def _create_file(destination: Path, original_path: str) -> BinaryIO:
    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
        return destination.open("xb")
    except OSError as error:
        if error.errno == errno.ENAMETOOLONG:
            raise IngestError("unsafe_path", {"name": original_path}) from error
        raise


def _chunks(source: BinaryIO, original_path: str) -> Iterator[bytes]:
    while True:
        try:
            chunk = source.read(CHUNK_BYTES)
        except _READ_ERRORS as error:
            raise IngestError("damaged_zip", {"name": original_path}) from error
        if not chunk:
            return
        yield chunk
