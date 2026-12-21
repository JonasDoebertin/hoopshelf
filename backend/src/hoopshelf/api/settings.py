import sqlite3
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request, Response
from pydantic import AfterValidator, BaseModel, StringConstraints

from hoopshelf.api.deps import get_db
from hoopshelf.api.errors import ApiError
from hoopshelf.api.schemas import AiSettingsOut, PasswordStatus, PreferredFormatChoice, SettingsOut
from hoopshelf.api.security import clear_session_cookie, set_session_cookie
from hoopshelf.config import Config
from hoopshelf.db.connection import transaction
from hoopshelf.db.sessions import create_session, delete_other_sessions
from hoopshelf.settings.formats import PREFERRED_FORMAT_CHOICES
from hoopshelf.settings.password import hash_password, store_password_fingerprint
from hoopshelf.settings.store import Settings, load_settings, save_settings

API_KEY_HINT_LENGTH = 4
PASSWORD_MAX_LENGTH = 200

router = APIRouter(prefix="/api")

PreferredFormatCode = Literal[*(code for code, _ in PREFERRED_FORMAT_CHOICES)]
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


class SettingsPatch(BaseModel):
    preferred_format: PreferredFormatCode | None = None
    language: LanguageCode | None = None


@router.get("/settings", operation_id="get_settings", response_model=SettingsOut)
def get_settings(
    request: Request, conn: Annotated[sqlite3.Connection, Depends(get_db)]
) -> SettingsOut:
    return _settings_out(load_settings(conn), request.app.state.config)


@router.patch("/settings", operation_id="update_settings", response_model=SettingsOut)
def update_settings(
    body: SettingsPatch, request: Request, conn: Annotated[sqlite3.Connection, Depends(get_db)]
) -> SettingsOut:
    changes = {key: value for key, value in body.model_dump().items() if value is not None}
    with transaction(conn):
        settings = save_settings(conn, changes)
    return _settings_out(settings, request.app.state.config)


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
        ai=AiSettingsOut(
            enabled=settings.ai_enabled,
            endpoint_url=settings.ai_endpoint_url or None,
            api_key_set=bool(settings.ai_api_key),
            api_key_last4=settings.ai_api_key[-API_KEY_HINT_LENGTH:] or None,
            extra_params=settings.ai_extra_params or None,
        ),
    )
