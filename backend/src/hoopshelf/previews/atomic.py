import os
import secrets
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

_NEW_FILE_MODE = 0o666


@contextmanager
def atomic_target(target: Path) -> Iterator[Path]:
    """Yield a temporary sibling of the target that replaces it when the block succeeds.

    Missing parent folders are created. The file gets the permissions of any new file,
    0o666 less the umask, so other users the umask admits can read it.
    If the block raises, the temporary file is removed and the target stays untouched.
    """
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = _new_sibling(target)
    try:
        yield temporary
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)


def _new_sibling(target: Path) -> Path:
    while True:
        candidate = target.with_name(f".{target.name}.{secrets.token_hex(8)}.tmp")
        try:
            descriptor = os.open(candidate, os.O_WRONLY | os.O_CREAT | os.O_EXCL, _NEW_FILE_MODE)
        except FileExistsError:
            continue
        os.close(descriptor)
        return candidate
