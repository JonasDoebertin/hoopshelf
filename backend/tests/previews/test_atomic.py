import os
import stat
from pathlib import Path

import pytest

from hoopshelf.previews.atomic import atomic_target


@pytest.fixture
def restore_umask():
    previous = os.umask(0o022)
    yield
    os.umask(previous)


@pytest.mark.parametrize(
    ("mask", "expected_mode"), [(0o022, 0o644), (0o027, 0o640)], ids=["umask-022", "umask-027"]
)
@pytest.mark.usefixtures("restore_umask")
def test_written_files_follow_the_umask(tmp_path: Path, mask: int, expected_mode: int):
    os.umask(mask)
    target = tmp_path / "preview.png"

    with atomic_target(target) as temporary:
        temporary.write_bytes(b"png")

    assert stat.S_IMODE(target.stat().st_mode) == expected_mode


def test_missing_parent_folders_are_created(tmp_path: Path):
    target = tmp_path / "previews" / "12" / "preview.png"

    with atomic_target(target) as temporary:
        temporary.write_bytes(b"png")

    assert target.read_bytes() == b"png"


def test_a_failed_block_leaves_the_previous_target_and_no_temporary_file(tmp_path: Path):
    target = tmp_path / "preview.png"
    target.write_bytes(b"previous")

    with pytest.raises(RuntimeError), atomic_target(target) as temporary:
        temporary.write_bytes(b"half")
        raise RuntimeError

    assert target.read_bytes() == b"previous"
    assert [path.name for path in tmp_path.iterdir()] == ["preview.png"]
