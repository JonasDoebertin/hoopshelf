import sqlite3
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, StringConstraints

from hoopshelf.api.deps import get_db
from hoopshelf.api.schemas import AiSettingsOut, PasswordStatus, PreferredFormatChoice, SettingsOut
from hoopshelf.config import Config
from hoopshelf.db.connection import transaction
from hoopshelf.settings.formats import PREFERRED_FORMAT_CHOICES
from hoopshelf.settings.store import Settings, load_settings, save_settings

API_KEY_HINT_LENGTH = 4

router = APIRouter(prefix="/api")

PreferredFormatCode = Literal[*(code for code, _ in PREFERRED_FORMAT_CHOICES)]
LanguageCode = Annotated[str, StringConstraints(pattern=r"^[a-z]{2}(-[A-Z]{2})?$")]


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
