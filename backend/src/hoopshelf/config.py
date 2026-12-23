from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

DEFAULT_MAX_UPLOAD_MB = 512
BYTES_PER_MB = 1024 * 1024
DEFAULT_UPDATE_CHECK_URL = "https://api.github.com/repos/JonasDoebertin/hoopshelf/releases/latest"


class ConfigError(ValueError):
    pass


@dataclass(frozen=True)
class Config:
    data_dir: Path
    library_dir: Path
    frontend_dir: Path | None
    password: str | None
    max_upload_bytes: int
    e2e: bool = False
    update_check_url: str = DEFAULT_UPDATE_CHECK_URL


def load_config(env: Mapping[str, str]) -> Config:
    frontend_dir = env.get("HOOPSHELF_FRONTEND_DIR")
    return Config(
        data_dir=Path(env.get("HOOPSHELF_DATA_DIR", "/data")),
        library_dir=Path(env.get("HOOPSHELF_LIBRARY_DIR", "/library")),
        frontend_dir=Path(frontend_dir) if frontend_dir else None,
        password=env.get("HOOPSHELF_PASSWORD") or None,
        max_upload_bytes=read_max_upload_mb(env) * BYTES_PER_MB,
        e2e=env.get("HOOPSHELF_E2E") == "1",
        update_check_url=env.get("HOOPSHELF_UPDATE_CHECK_URL") or DEFAULT_UPDATE_CHECK_URL,
    )


def read_max_upload_mb(env: Mapping[str, str]) -> int:
    value = env.get("HOOPSHELF_MAX_UPLOAD_MB", "").strip()
    if not value:
        return DEFAULT_MAX_UPLOAD_MB
    if not value.isdecimal() or int(value) == 0:
        raise ConfigError(
            f"HOOPSHELF_MAX_UPLOAD_MB must be a whole number of megabytes above zero, got {value!r}"
        )
    return int(value)
