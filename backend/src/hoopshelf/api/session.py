import math
import sqlite3
import threading
from collections import deque
from datetime import datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field

import hoopshelf
from hoopshelf.api.deps import get_db
from hoopshelf.api.errors import ApiError
from hoopshelf.api.schemas import SessionOut
from hoopshelf.api.security import SESSION_COOKIE, session_use, set_session_cookie
from hoopshelf.db.connection import transaction
from hoopshelf.db.sessions import SessionUse, create_session, delete_expired_sessions
from hoopshelf.settings.password import check_password, password_source
from hoopshelf.settings.store import load_settings

MAX_FAILED_SIGN_INS = 5
FAILED_SIGN_IN_WINDOW = timedelta(seconds=60)
SIGN_IN_PASSWORD_MAX_LENGTH = 1000

router = APIRouter(prefix="/api")


class SignInLimiter:
    """Counts wrong passwords for the whole instance and refuses sign-ins after too many.

    An attempt counts from its start, so parallel guesses cannot slip past the limit;
    a right password takes its attempt back."""

    def __init__(self) -> None:
        self._attempts: deque[datetime] = deque()
        self._lock = threading.Lock()

    def start_attempt(self, now: datetime) -> int | None:
        """Counts an attempt, or answers how many seconds to wait before the next one."""
        with self._lock:
            while self._attempts and self._attempts[0] + FAILED_SIGN_IN_WINDOW <= now:
                self._attempts.popleft()
            if len(self._attempts) >= MAX_FAILED_SIGN_INS:
                remaining = self._attempts[0] + FAILED_SIGN_IN_WINDOW - now
                return max(1, math.ceil(remaining.total_seconds()))
            self._attempts.append(now)
            return None

    def forget_attempt(self, started: datetime) -> None:
        with self._lock:
            if started in self._attempts:
                self._attempts.remove(started)


class SignIn(BaseModel):
    password: str = Field(max_length=SIGN_IN_PASSWORD_MAX_LENGTH)


@router.get("/session", operation_id="get_session", response_model=SessionOut)
def get_session(
    request: Request, response: Response, conn: Annotated[sqlite3.Connection, Depends(get_db)]
) -> SessionOut:
    settings = load_settings(conn)
    source = password_source(request.app.state.config, settings)
    use = SessionUse.VALID if source is None else session_use(conn, request)
    if use is SessionUse.REFRESHED:
        set_session_cookie(response, request, request.cookies[SESSION_COOKIE])
    return SessionOut(
        password_required=source is not None,
        signed_in=use is not SessionUse.INVALID,
        password_source=source,
        language=settings.language,
        version=hoopshelf.__version__,
    )


@router.post("/session", operation_id="sign_in", status_code=204)
def sign_in(
    body: SignIn, request: Request, conn: Annotated[sqlite3.Connection, Depends(get_db)]
) -> Response:
    now = request.app.state.clock()
    config = request.app.state.config
    settings = load_settings(conn)
    response = Response(status_code=204)
    if password_source(config, settings) is None:
        return response
    limiter: SignInLimiter = request.app.state.sign_in_limiter
    retry_after = limiter.start_attempt(now)
    if retry_after is not None:
        raise ApiError(
            429,
            "too_many_attempts",
            {"retry_after_seconds": retry_after},
            headers={"Retry-After": str(retry_after)},
        )
    if not check_password(config, settings, body.password):
        raise ApiError(401, "wrong_password")
    limiter.forget_attempt(now)
    with transaction(conn):
        delete_expired_sessions(conn, now)
        token = create_session(conn, now)
    set_session_cookie(response, request, token)
    return response
