MAKER_NAME = "Jonas Döbertin"
MAKER_URL = "https://github.com/JonasDoebertin"
REPOSITORY_URL = "https://github.com/JonasDoebertin/hoopshelf"
LICENSE = "MIT"


def release_notes_url(version: str) -> str:
    return f"{REPOSITORY_URL}/releases/tag/v{version}"
