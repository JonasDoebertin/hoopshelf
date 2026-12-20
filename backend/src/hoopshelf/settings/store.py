import json
import sqlite3
from collections.abc import Mapping
from dataclasses import dataclass, field, fields

from hoopshelf.db.connection import transaction
from hoopshelf.settings.formats import PREFERRED_FORMAT_CHOICES


@dataclass(frozen=True)
class Settings:
    preferred_format: str = "PES"
    language: str = "en"
    password_hash: str | None = None
    ai_enabled: bool = False
    ai_endpoint_url: str = ""
    ai_api_key: str = ""
    ai_extra_params: dict = field(default_factory=dict)


SETTING_KEYS = frozenset(f.name for f in fields(Settings))
PREFERRED_FORMAT_CODES = frozenset(code for code, _ in PREFERRED_FORMAT_CHOICES)


def load_settings(conn: sqlite3.Connection) -> Settings:
    rows = conn.execute("SELECT key, value FROM settings").fetchall()
    stored = {row["key"]: json.loads(row["value"]) for row in rows}
    return Settings(**{key: value for key, value in stored.items() if key in SETTING_KEYS})


def save_settings(conn: sqlite3.Connection, changes: Mapping[str, object]) -> Settings:
    unknown_keys = set(changes) - SETTING_KEYS
    if unknown_keys:
        raise KeyError(f"Unknown settings: {', '.join(sorted(unknown_keys))}")
    if changes.get("preferred_format", "PES") not in PREFERRED_FORMAT_CODES:
        raise ValueError(f"Unsupported preferred format: {changes['preferred_format']}")

    with transaction(conn):
        conn.executemany(
            "INSERT INTO settings (key, value) VALUES (?, ?) "
            "ON CONFLICT (key) DO UPDATE SET value = excluded.value",
            [(key, json.dumps(value)) for key, value in changes.items()],
        )
    return load_settings(conn)
