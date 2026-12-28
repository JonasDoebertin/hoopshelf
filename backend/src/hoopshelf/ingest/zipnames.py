import re
import unicodedata
import zipfile
from pathlib import PurePosixPath

_UTF8_FLAG = 0x800
_MAX_COMPONENT_BYTES = 200
_DRIVE_PREFIX = re.compile(r"^[A-Za-z]:")
_PATH_SEPARATORS = re.compile(r"[/\\]")
_FORBIDDEN_CHARACTERS = re.compile(r'[<>:"|?*\x00-\x1f\x7f]')
_DEVICE_NAMES = frozenset(
    {"con", "prn", "aux", "nul"}
    | {f"com{number}" for number in range(1, 10)}
    | {f"lpt{number}" for number in range(1, 10)}
)
_SYSTEM_NAMES = frozenset(
    {
        "__macosx",
        ".ds_store",
        "thumbs.db",
        "ehthumbs.db",
        "desktop.ini",
        ".spotlight-v100",
        ".trashes",
    }
)
_SYSTEM_PREFIXES = ("._", "~$")


class UnsafePath(ValueError):
    pass


def raw_name(info: zipfile.ZipInfo) -> bytes:
    """Recover the file name bytes as stored in the archive.

    zipfile decodes names as UTF-8 when the flag is set and as cp437 otherwise.
    cp437 maps every byte value, so encoding again restores the original bytes.
    """
    encoding = "utf-8" if info.flag_bits & _UTF8_FLAG else "cp437"
    return info.orig_filename.encode(encoding)


def decode_zip_name(raw: bytes, utf8_flag: bool) -> str:
    if utf8_flag:
        try:
            decoded = raw.decode("utf-8")
        except UnicodeDecodeError as error:
            raise UnsafePath("File name is flagged as UTF-8 but is not valid UTF-8") from error
    else:
        try:
            decoded = raw.decode("utf-8")
        except UnicodeDecodeError:
            decoded = raw.decode("cp850")
    return unicodedata.normalize("NFC", decoded)


def is_system_file(path: PurePosixPath) -> bool:
    for part in path.parts:
        lowered = part.lower()
        if lowered in _SYSTEM_NAMES or lowered.startswith(_SYSTEM_PREFIXES):
            return True
    return False


def safe_relative_path(name: str) -> PurePosixPath:
    if "\x00" in name:
        raise UnsafePath("File name contains a NUL character")
    unified = _DRIVE_PREFIX.sub("", name.replace("\\", "/"))
    components = [part for part in unified.split("/") if part not in ("", ".")]
    if ".." in components:
        raise UnsafePath(f"File name leaves the target folder: {name!r}")
    if not components:
        raise UnsafePath("File name is empty")
    return PurePosixPath(*components)


def replace_path_separators(name: str) -> str:
    return _PATH_SEPARATORS.sub("_", name)


def sanitize_component(name: str) -> str:
    cleaned = _FORBIDDEN_CHARACTERS.sub("_", name).rstrip(". ")
    if not cleaned:
        return "_"
    if cleaned.split(".", 1)[0].rstrip(" ").lower() in _DEVICE_NAMES:
        cleaned = f"_{cleaned}"
    return _shorten(cleaned)


def numbered_component(name: str, number: int) -> str:
    stem, extension = _split_extension(name)
    suffix = f" ({number})"
    stem_budget = _MAX_COMPONENT_BYTES - len(extension.encode()) - len(suffix.encode())
    if stem_budget < 1:
        stem, extension = name, ""
        stem_budget = _MAX_COMPONENT_BYTES - len(suffix.encode())
    return _truncate(stem, stem_budget) + suffix + extension


def _shorten(name: str) -> str:
    if len(name.encode()) <= _MAX_COMPONENT_BYTES:
        return name
    stem, extension = _split_extension(name)
    stem_budget = _MAX_COMPONENT_BYTES - len(extension.encode())
    if stem_budget < 1:
        stem, extension, stem_budget = name, "", _MAX_COMPONENT_BYTES
    shortened = _truncate(stem, stem_budget).rstrip(". ")
    return (shortened or "_") + extension


def _split_extension(name: str) -> tuple[str, str]:
    stem, dot, extension = name.rpartition(".")
    if not dot or not stem:
        return name, ""
    return stem, f".{extension}"


def _truncate(text: str, max_bytes: int) -> str:
    return text.encode()[:max_bytes].decode(errors="ignore")
