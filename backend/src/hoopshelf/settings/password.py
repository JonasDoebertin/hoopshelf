import base64
import hashlib
import hmac
import json
import secrets
import sqlite3
from typing import Literal

from hoopshelf.config import Config
from hoopshelf.db.sessions import delete_other_sessions
from hoopshelf.settings.store import Settings, load_settings, save_settings

PasswordSource = Literal["env", "settings"]

SCRYPT_LOG2_N = 15
SCRYPT_R = 8
SCRYPT_P = 1
SALT_BYTES = 16
KEY_BYTES = 32
MAX_ACCEPTED_LOG2_N = 20
MAX_ACCEPTED_R = 32
MAX_ACCEPTED_P = 16
SCRYPT_MAX_MEMORY = 256 * 1024 * 1024
FINGERPRINT_KEY = "password_fingerprint"


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(SALT_BYTES)
    key = _scrypt(password, salt, SCRYPT_LOG2_N, SCRYPT_R, SCRYPT_P)
    return "$".join(
        ["scrypt", str(SCRYPT_LOG2_N), str(SCRYPT_R), str(SCRYPT_P), _encode(salt), _encode(key)]
    )


def verify_password(password: str, stored: str) -> bool:
    parts = stored.split("$")
    if len(parts) != 6 or parts[0] != "scrypt":
        return False
    try:
        log2_n, r, p = (int(part) for part in parts[1:4])
        salt, key = _decode(parts[4]), _decode(parts[5])
    except ValueError:
        return False
    acceptable = (
        1 <= log2_n <= MAX_ACCEPTED_LOG2_N
        and 1 <= r <= MAX_ACCEPTED_R
        and 1 <= p <= MAX_ACCEPTED_P
        and salt
        and key
    )
    if not acceptable:
        return False
    try:
        candidate = _scrypt(password, salt, log2_n, r, p, len(key))
    except ValueError:
        return False
    return hmac.compare_digest(candidate, key)


def password_source(config: Config, settings: Settings) -> PasswordSource | None:
    if config.password:
        return "env"
    if settings.password_hash:
        return "settings"
    return None


def check_password(config: Config, settings: Settings, candidate: str) -> bool:
    match password_source(config, settings):
        case "env":
            return hmac.compare_digest(_sha256(candidate), _sha256(config.password))
        case "settings":
            return verify_password(candidate, settings.password_hash)
        case _:
            return False


def password_fingerprint(config: Config, settings: Settings, *, salt: bytes | None = None) -> str:
    """Identifies the active password without revealing it, so a change can end old sessions.

    The environment password is stretched with scrypt and a random salt per install,
    which the fingerprint carries; compare with `fingerprint_matches`."""
    match password_source(config, settings):
        case "env":
            salt = salt or secrets.token_bytes(SALT_BYTES)
            key = _scrypt(config.password, salt, SCRYPT_LOG2_N, SCRYPT_R, SCRYPT_P)
            return f"env:{_encode(salt)}:{_encode(key)}"
        case "settings":
            return f"settings:{hashlib.sha256(settings.password_hash.encode()).hexdigest()}"
        case _:
            return "none"


def fingerprint_matches(config: Config, settings: Settings, stored: object) -> bool:
    if not isinstance(stored, str):
        return False
    if password_source(config, settings) != "env":
        return stored == password_fingerprint(config, settings)
    parts = stored.split(":")
    if len(parts) != 3 or parts[0] != "env":
        return False
    try:
        salt = _decode(parts[1])
    except ValueError:
        return False
    if not salt:
        return False
    expected = password_fingerprint(config, settings, salt=salt)
    return hmac.compare_digest(expected.encode(), stored.encode())


def store_password_fingerprint(conn: sqlite3.Connection, config: Config) -> None:
    conn.execute(
        "INSERT INTO settings (key, value) VALUES (?, ?) "
        "ON CONFLICT (key) DO UPDATE SET value = excluded.value",
        (FINGERPRINT_KEY, json.dumps(password_fingerprint(config, load_settings(conn)))),
    )


def forget_stored_password_if_env_set(conn: sqlite3.Connection, config: Config) -> None:
    """The environment password replaces one set in the settings, so a lost one cannot return
    once the variable is removed again."""
    if config.password and load_settings(conn).password_hash is not None:
        save_settings(conn, {"password_hash": None})


def end_sessions_if_password_changed(conn: sqlite3.Connection, config: Config) -> None:
    """Ends every session when the password changed outside the app, such as in the environment."""
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (FINGERPRINT_KEY,)).fetchone()
    stored = json.loads(row["value"]) if row else None
    if not fingerprint_matches(config, load_settings(conn), stored):
        delete_other_sessions(conn, None)
        store_password_fingerprint(conn, config)


def _scrypt(
    password: str, salt: bytes, log2_n: int, r: int, p: int, key_bytes: int = KEY_BYTES
) -> bytes:
    return hashlib.scrypt(
        _utf8(password),
        salt=salt,
        n=2**log2_n,
        r=r,
        p=p,
        maxmem=SCRYPT_MAX_MEMORY,
        dklen=key_bytes,
    )


def _sha256(text: str) -> bytes:
    return hashlib.sha256(_utf8(text)).digest()


def _encode(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _decode(text: str) -> bytes:
    return base64.b64decode(text, validate=True)


def _utf8(text: str) -> bytes:
    return text.encode("utf-8", "surrogatepass")
