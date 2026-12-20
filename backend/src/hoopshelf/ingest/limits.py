from dataclasses import dataclass

from hoopshelf.ingest.errors import IngestError


@dataclass(frozen=True)
class IngestLimits:
    max_entries: int = 10_000
    max_file_bytes: int = 512 * 1024**2
    max_total_bytes: int = 2 * 1024**3
    max_compression_ratio: int = 200
    ratio_check_floor_bytes: int = 1024**2
    max_nested_depth: int = 2
    max_nested_archives: int = 50


class UnpackBudget:
    """Running totals of one unpack run, checked against the limits."""

    def __init__(self, limits: IngestLimits) -> None:
        self.limits = limits
        self.entries = 0
        self.nested_archives = 0
        self.bytes_on_disk = 0
        self.discarded_bytes = 0

    @property
    def remaining_entries(self) -> int:
        return self.limits.max_entries - self.entries

    def count_entries(self, count: int) -> None:
        self.check_new_entries(count)
        self.entries += count

    def check_new_entries(self, count: int) -> None:
        if count > self.remaining_entries:
            raise IngestError("too_many_files", {"limit": self.limits.max_entries})

    def check_declared_size(self, name: str, declared_size: int, compressed_size: int) -> None:
        self._check_size(name, declared_size, compressed_size)

    def check_written_size(self, name: str, written_size: int, compressed_size: int) -> None:
        self._check_size(name, written_size, compressed_size)

    def add_to_disk(self, size: int) -> None:
        self.bytes_on_disk += size

    def remove_from_disk(self, size: int) -> None:
        self.bytes_on_disk -= size

    def discard_written(self, size: int) -> None:
        """Count bytes of rolled-back work that was written once and is never refunded."""
        self.discarded_bytes += size

    def admit_nested_archive(self, depth: int) -> bool:
        if depth > self.limits.max_nested_depth:
            return False
        if self.nested_archives >= self.limits.max_nested_archives:
            return False
        self.nested_archives += 1
        return True

    def _check_size(self, name: str, size: int, compressed_size: int) -> None:
        limits = self.limits
        if size > limits.max_file_bytes:
            raise IngestError("file_too_large", {"name": name, "limit": limits.max_file_bytes})
        if self.bytes_on_disk + self.discarded_bytes + size > limits.max_total_bytes:
            raise IngestError("unpacked_too_large", {"limit": limits.max_total_bytes})
        if self._exceeds_ratio(size, compressed_size):
            raise IngestError("suspicious_compression", {"name": name})

    def _exceeds_ratio(self, size: int, compressed_size: int) -> bool:
        if size <= self.limits.ratio_check_floor_bytes:
            return False
        return size > self.limits.max_compression_ratio * max(compressed_size, 1)
