import json
import sqlite3
from dataclasses import replace
from typing import Annotated, Any
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, Request, Response
from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints, WithJsonSchema

from hoopshelf.ai.client import AiConfig, test_connection
from hoopshelf.api.deps import get_db
from hoopshelf.api.errors import ApiError
from hoopshelf.api.schemas import (
    AiConnectionTestOut,
    AiSettingsOut,
    PasswordStatus,
    PreferredFormatChoice,
    PreferredFormatCode,
    SettingsOut,
)
from hoopshelf.api.security import clear_session_cookie, set_session_cookie
from hoopshelf.config import Config
from hoopshelf.db.connection import transaction
from hoopshelf.db.sessions import create_session, delete_other_sessions
from hoopshelf.db.taxonomy import translate_default_categories
from hoopshelf.settings.formats import PREFERRED_FORMAT_CHOICES
from hoopshelf.settings.password import hash_password, store_password_fingerprint
from hoopshelf.settings.store import Settings, load_settings, save_settings

API_KEY_HINT_LENGTH = 4
API_KEY_MIN_LENGTH_FOR_HINT = 9
API_KEY_MAX_LENGTH = 4096
ENDPOINT_URL_MAX_LENGTH = 2048
EXTRA_PARAMS_MAX_BYTES = 16 * 1024
EXTRA_PARAMS_MAX_DEPTH = 32
DEFAULT_PORTS = {"http": 80, "https": 443}
PASSWORD_MAX_LENGTH = 200

router = APIRouter(prefix="/api")

LanguageCode = Annotated[str, StringConstraints(pattern=r"^[a-z]{2}(-[A-Z]{2})?$")]


def _not_only_whitespace(password: str) -> str:
    if not password.strip():
        raise ValueError("The password needs at least one visible character")
    return password


NewPasswordText = Annotated[
    str,
    StringConstraints(min_length=1, max_length=PASSWORD_MAX_LENGTH),
    AfterValidator(_not_only_whitespace),
]


class NewPassword(BaseModel):
    password: NewPasswordText


ExtraParamsInput = Annotated[
    Any,
    WithJsonSchema(
        {
            "anyOf": [{"type": "object", "additionalProperties": True}, {"type": "string"}],
            "description": "A JSON object, or text that holds one; empty text removes them.",
        }
    ),
]


class AiSettingsPatch(BaseModel):
    """The AI fields to change; a field left out keeps its stored value."""

    model_config = ConfigDict(extra="forbid")

    enabled: bool | None = None
    endpoint_url: str | None = None
    api_key: str | None = None
    extra_params: ExtraParamsInput = None


class SettingsPatch(BaseModel):
    preferred_format: PreferredFormatCode | None = None
    language: LanguageCode | None = None
    update_check_enabled: bool | None = None
    ai: AiSettingsPatch | None = None


@router.get("/settings", operation_id="get_settings", response_model=SettingsOut)
def get_settings(
    request: Request, conn: Annotated[sqlite3.Connection, Depends(get_db)]
) -> SettingsOut:
    return _settings_out(load_settings(conn), request.app.state.config)


@router.patch("/settings", operation_id="update_settings", response_model=SettingsOut)
def update_settings(
    body: SettingsPatch, request: Request, conn: Annotated[sqlite3.Connection, Depends(get_db)]
) -> SettingsOut:
    changes = {
        key: value for key, value in body.model_dump(exclude={"ai"}).items() if value is not None
    }
    with transaction(conn):
        if body.ai is not None:
            changes |= _ai_changes(load_settings(conn), body.ai)
        settings = save_settings(conn, changes)
        if "language" in changes:
            translate_default_categories(conn, settings.language)
    return _settings_out(settings, request.app.state.config)


@router.post(
    "/settings/ai/test", operation_id="test_ai_connection", response_model=AiConnectionTestOut
)
def test_ai_connection(
    body: AiSettingsPatch, conn: Annotated[sqlite3.Connection, Depends(get_db)]
) -> AiConnectionTestOut:
    """Sends a tiny request with the given fields, filled up from the stored ones.

    Nothing is stored, so values can be tried before they are saved.
    """
    stored = load_settings(conn)
    settings = replace(stored, **_ai_changes(stored, body))
    if not settings.ai_endpoint_url:
        raise ApiError(422, "ai_endpoint_required")
    result = test_connection(
        AiConfig(settings.ai_endpoint_url, settings.ai_api_key, settings.ai_extra_params)
    )
    return AiConnectionTestOut(
        ok=result.ok,
        latency_ms=result.latency_ms,
        error_code=result.error_code,
        status=result.status,
    )


@router.put("/settings/password", operation_id="set_password", response_model=SettingsOut)
def set_password(
    body: NewPassword,
    request: Request,
    response: Response,
    conn: Annotated[sqlite3.Connection, Depends(get_db)],
) -> SettingsOut:
    """Stores a new password, ends every other session and keeps this browser signed in."""
    config = _unlocked_config(request)
    password_hash = hash_password(body.password)
    with transaction(conn):
        settings = save_settings(conn, {"password_hash": password_hash})
        token = create_session(conn, request.app.state.clock())
        delete_other_sessions(conn, token)
        store_password_fingerprint(conn, config)
    request.app.state.password_state.forget()
    set_session_cookie(response, request, token)
    return _settings_out(settings, config)


@router.delete("/settings/password", operation_id="remove_password", response_model=SettingsOut)
def remove_password(
    request: Request, response: Response, conn: Annotated[sqlite3.Connection, Depends(get_db)]
) -> SettingsOut:
    config = _unlocked_config(request)
    with transaction(conn):
        settings = save_settings(conn, {"password_hash": None})
        delete_other_sessions(conn, None)
        store_password_fingerprint(conn, config)
    request.app.state.password_state.forget()
    clear_session_cookie(response, request)
    return _settings_out(settings, config)


def _ai_changes(settings: Settings, fields: AiSettingsPatch) -> dict[str, object]:
    """Checked settings changes for the given fields; AI switched on needs an endpoint.

    The stored key belongs to the origin of the stored endpoint. Moving the endpoint to
    another origin without sending a key drops it, so it never reaches a host it was not
    entered for.
    """
    changes: dict[str, object] = {}
    if fields.enabled is not None:
        changes["ai_enabled"] = fields.enabled
    if fields.endpoint_url is not None:
        changes["ai_endpoint_url"] = _endpoint_url(fields.endpoint_url)
    if fields.api_key is not None:
        changes["ai_api_key"] = _api_key(fields.api_key)
    if fields.extra_params is not None:
        changes["ai_extra_params"] = _extra_params(fields.extra_params)
    if _moves_stored_key(settings, changes):
        changes["ai_api_key"] = ""
    merged = replace(settings, **changes)
    if merged.ai_enabled and not merged.ai_endpoint_url:
        raise ApiError(422, "ai_endpoint_required")
    return changes


def _moves_stored_key(settings: Settings, changes: dict[str, object]) -> bool:
    return (
        bool(settings.ai_api_key)
        and "ai_api_key" not in changes
        and "ai_endpoint_url" in changes
        and _origin(changes["ai_endpoint_url"]) != _origin(settings.ai_endpoint_url)
    )


def _origin(url: str) -> tuple[str, str, int] | None:
    """Scheme, host and port of a checked endpoint URL; None when there is none."""
    if not url:
        return None
    parts = urlsplit(url)
    scheme = parts.scheme.lower()
    return scheme, parts.hostname, parts.port or DEFAULT_PORTS[scheme]


def _endpoint_url(text: str) -> str:
    """An http or https URL with a host and no credentials; empty text removes the endpoint.

    Credentials in the URL would replace the key and show up wherever the URL is shown.
    """
    url = text.strip()
    if not url:
        return ""
    if len(url) > ENDPOINT_URL_MAX_LENGTH or not _is_visible_without_spaces(url):
        raise ApiError(422, "invalid_endpoint_url")
    try:
        parts = urlsplit(url)
        valid = (
            parts.scheme.lower() in DEFAULT_PORTS
            and bool(parts.hostname)
            and "@" not in parts.netloc
            and (parts.port is None or parts.port > 0)
        )
    except ValueError:
        valid = False
    if not valid:
        raise ApiError(422, "invalid_endpoint_url")
    return url


def _is_visible_without_spaces(text: str) -> bool:
    return all(character.isprintable() and not character.isspace() for character in text)


def _api_key(text: str) -> str:
    """A key that can be sent in a header: printable ASCII; empty text removes the key."""
    key = text.strip()
    if len(key) > API_KEY_MAX_LENGTH or not (key.isascii() and key.isprintable()):
        raise ApiError(422, "invalid_api_key")
    return key


def _extra_params(value: object) -> dict:
    """A JSON object of at most 16 KiB and 32 levels; NaN and infinity are refused.

    JSON has no NaN or infinity, and deeper values could not be sent back in responses.
    """
    invalid = ApiError(422, "invalid_extra_params")
    if isinstance(value, str):
        if not value.strip():
            return {}
        try:
            value = json.loads(value)
        except ValueError, RecursionError:
            raise invalid from None
    if not isinstance(value, dict) or _nesting_depth(value) > EXTRA_PARAMS_MAX_DEPTH:
        raise invalid
    try:
        encoded = json.dumps(value, allow_nan=False, separators=(",", ":")).encode()
    except ValueError, RecursionError:
        raise invalid from None
    if len(encoded) > EXTRA_PARAMS_MAX_BYTES:
        raise invalid
    return value


def _nesting_depth(value: object) -> int:
    """How many objects and arrays are nested inside each other, counted level by level."""
    depth, level = 0, [value]
    while containers := [item for item in level if isinstance(item, dict | list)]:
        depth += 1
        level = [
            child
            for container in containers
            for child in (container.values() if isinstance(container, dict) else container)
        ]
    return depth


def _unlocked_config(request: Request) -> Config:
    config: Config = request.app.state.config
    if config.password is not None:
        raise ApiError(409, "password_locked")
    return config


def _settings_out(settings: Settings, config: Config) -> SettingsOut:
    locked_by_env = config.password is not None
    return SettingsOut(
        preferred_format=settings.preferred_format,
        preferred_format_choices=[
            PreferredFormatChoice(code=code, machines=machines)
            for code, machines in PREFERRED_FORMAT_CHOICES
        ],
        language=settings.language,
        password=PasswordStatus(
            set=locked_by_env or settings.password_hash is not None,
            locked_by_env=locked_by_env,
        ),
        update_check_enabled=settings.update_check_enabled,
        ai=AiSettingsOut(
            enabled=settings.ai_enabled,
            endpoint_url=settings.ai_endpoint_url or None,
            api_key_set=bool(settings.ai_api_key),
            api_key_last4=_api_key_hint(settings.ai_api_key),
            extra_params=settings.ai_extra_params or None,
        ),
    )


def _api_key_hint(api_key: str) -> str | None:
    """The last characters of the key, unless they would give away most of a short key."""
    if len(api_key) < API_KEY_MIN_LENGTH_FOR_HINT:
        return None
    return api_key[-API_KEY_HINT_LENGTH:]
