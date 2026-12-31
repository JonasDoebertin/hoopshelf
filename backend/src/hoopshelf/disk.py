"""Makes sure that what was written survives a power loss."""

import os
from pathlib import Path
from typing import BinaryIO


def write_to_disk(file: BinaryIO) -> None:
    file.flush()
    os.fsync(file.fileno())


def write_folder_to_disk(folder: Path) -> None:
    descriptor = os.open(folder, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
