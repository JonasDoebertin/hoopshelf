from pathlib import Path
from typing import Literal

from hoopshelf.config import Config

DATABASE_FILE_NAME = "hoopshelf.db"
INTERNAL_DIR_NAME = ".hoopshelf"


class Paths:
    def __init__(self, config: Config) -> None:
        self._data_dir = config.data_dir
        self._library_dir = config.library_dir

    @property
    def db_file(self) -> Path:
        return self._data_dir / DATABASE_FILE_NAME

    @property
    def previews_dir(self) -> Path:
        return self._data_dir / "previews"

    @property
    def library_dir(self) -> Path:
        return self._library_dir

    @property
    def incoming_dir(self) -> Path:
        return self._library_dir / INTERNAL_DIR_NAME / "incoming"

    @property
    def outgoing_dir(self) -> Path:
        return self._library_dir / INTERNAL_DIR_NAME / "outgoing"

    def pattern_dir(self, folder_name: str) -> Path:
        return self._library_dir / folder_name

    def pattern_files_dir(self, folder_name: str) -> Path:
        return self.pattern_dir(folder_name) / "files"

    def pattern_original_dir(self, folder_name: str) -> Path:
        return self.pattern_dir(folder_name) / "original"

    def pattern_previews_dir(self, pattern_id: int) -> Path:
        return self.previews_dir / str(pattern_id)

    def image_derivative(
        self, pattern_id: int, image_id: int, size: Literal["thumb", "full"]
    ) -> Path:
        return self.pattern_previews_dir(pattern_id) / f"image-{image_id}-{size}.webp"

    def page_preview(self, pattern_id: int, file_id: int) -> Path:
        return self.pattern_previews_dir(pattern_id) / f"page-{file_id}.webp"

    def incoming_part(self, job_id: str) -> Path:
        return self.incoming_dir / f"{job_id}.zip.part"

    def incoming_zip(self, job_id: str) -> Path:
        return self.incoming_dir / f"{job_id}.zip"

    def incoming_unpack_dir(self, job_id: str) -> Path:
        return self.incoming_dir / job_id

    def ensure_directories(self) -> None:
        self.previews_dir.mkdir(parents=True, exist_ok=True)
        self.incoming_dir.mkdir(parents=True, exist_ok=True)
        self.outgoing_dir.mkdir(parents=True, exist_ok=True)
