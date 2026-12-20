from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

DEFAULT_MAX_UPLOAD_MB = 512


@dataclass(frozen=True)
class Config:
    data_dir: Path
    library_dir: Path
    frontend_dir: Path | None
    password: str | None
    max_upload_bytes: int
    e2e: bool = False


def load_config(env: Mapping[str, str]) -> Config:
    frontend_dir = env.get("HOOPSHELF_FRONTEND_DIR")
    max_upload_mb = int(env.get("HOOPSHELF_MAX_UPLOAD_MB", DEFAULT_MAX_UPLOAD_MB))
    return Config(
        data_dir=Path(env.get("HOOPSHELF_DATA_DIR", "/data")),
        library_dir=Path(env.get("HOOPSHELF_LIBRARY_DIR", "/library")),
        frontend_dir=Path(frontend_dir) if frontend_dir else None,
        password=env.get("HOOPSHELF_PASSWORD") or None,
        max_upload_bytes=max_upload_mb * 1024 * 1024,
        e2e=env.get("HOOPSHELF_E2E") == "1",
    )
