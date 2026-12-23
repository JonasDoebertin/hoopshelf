import json
import re
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi import WebSocket
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from starlette.requests import HTTPConnection
from starlette.websockets import WebSocketDisconnect

from hoopshelf.api import deps, security, testing
from hoopshelf.api.security import OPEN_API_ROUTES, PasswordState, is_api_path
from hoopshelf.api.session import SignInLimiter
from hoopshelf.config import Config
from hoopshelf.db.connection import connect, transaction
from hoopshelf.db.sessions import SessionUse
from hoopshelf.main import API_ROUTERS, create_app
from hoopshelf.settings.password import FINGERPRINT_KEY

REQUEST_HEADERS = {"X-Hoopshelf-Request": "1"}
SESSION_COOKIE = "hoopshelf_session"
ONE_YEAR_SECONDS = 365 * 24 * 60 * 60
SIGN_IN_REQUIRED = {"error": {"code": "sign_in_required", "params": {}}}


class FakeClock:
    def __init__(self) -> None:
        self.now = datetime(2027, 1, 1, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **delta: float) -> None:
        self.now += timedelta(**delta)


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def env_config(config):
    return replace(config, password="hoop")


@pytest.fixture
def open_app(config, clock):
    app = create_app(config, start_worker=False, clock=clock)
    with TestClient(app, headers=REQUEST_HEADERS):
        yield app


@pytest.fixture
def env_app(env_config, clock):
    app = create_app(env_config, start_worker=False, clock=clock)
    with TestClient(app, headers=REQUEST_HEADERS):
        yield app


def browser(app, **kwargs) -> TestClient:
    """A client with its own cookie jar, like one more browser on another device."""
    return TestClient(app, headers=REQUEST_HEADERS, **kwargs)


def sign_in(client, password="hoop"):
    return client.post("/api/session", json={"password": password})


def signed_in_browser(app, password="hoop") -> TestClient:
    client = browser(app)
    assert sign_in(client, password).status_code == 204
    return client


def session_count(config) -> int:
    conn = connect(config.data_dir / "hoopshelf.db")
    try:
        return conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
    finally:
        conn.close()


def test_without_a_password_everything_is_open(open_app):
    client = browser(open_app)

    assert client.get("/api/patterns").status_code == 200
    session = client.get("/api/session").json()
    assert session["password_required"] is False
    assert session["signed_in"] is True
    assert session["password_source"] is None


@pytest.mark.parametrize(
    ("method", "path"),
    [("GET", "/api/patterns"), ("GET", "/api/images/1/thumb"), ("POST", "/api/uploads")],
)
def test_environment_password_closes_the_api(env_app, method, path):
    response = browser(env_app).request(method, path, content=b"zip")

    assert response.status_code == 401
    assert response.json() == SIGN_IN_REQUIRED
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"


AI_REQUESTS = [
    ("GET", "/api/settings", None),
    ("PATCH", "/api/settings", lambda url: {"ai": {"enabled": True, "endpoint_url": url}}),
    ("POST", "/api/settings/ai/test", lambda url: {"endpoint_url": url, "api_key": "sk-test"}),
    ("POST", "/api/patterns/1/suggestions", None),
    ("PUT", "/api/patterns/1/suggestions/title", lambda url: {"state": "accepted"}),
    ("PUT", "/api/patterns/1/suggestions/category", lambda url: {"state": "accepted"}),
    ("PUT", "/api/patterns/1/suggestions/tags", lambda url: {"state": "dismissed"}),
    ("PUT", "/api/patterns/1/suggestions/tags", lambda url: {"tag": "leaf", "state": "accepted"}),
]


@pytest.mark.parametrize(
    ("method", "path", "body"), AI_REQUESTS, ids=[f"{m} {p}" for m, p, _ in AI_REQUESTS]
)
def test_ai_routes_need_a_session(env_app, ai_service, method, path, body):
    response = browser(env_app).request(method, path, json=body(ai_service.url) if body else None)

    assert response.status_code == 401
    assert response.json() == SIGN_IN_REQUIRED
    assert ai_service.requests == []


def test_health_and_session_stay_open(env_app):
    client = browser(env_app)

    assert client.get("/api/health").status_code == 200
    response = client.get("/api/session")
    assert response.status_code == 200
    assert response.json()["password_required"] is True
    assert response.json()["signed_in"] is False
    assert response.json()["password_source"] == "env"


def test_wrong_password_is_refused(env_app):
    client = browser(env_app)

    response = sign_in(client, "loop")

    assert response.status_code == 401
    assert response.json() == {"error": {"code": "wrong_password", "params": {}}}
    assert SESSION_COOKIE not in response.cookies
    assert client.get("/api/patterns").status_code == 401


def test_right_password_signs_the_browser_in(env_app):
    client = browser(env_app)

    response = sign_in(client)

    assert response.status_code == 204
    cookie = response.headers["set-cookie"]
    assert cookie.startswith(f"{SESSION_COOKIE}=")
    assert "HttpOnly" in cookie
    assert "SameSite=lax" in cookie
    assert "Path=/" in cookie
    assert f"Max-Age={ONE_YEAR_SECONDS}" in cookie
    assert "Secure" not in cookie
    assert client.get("/api/patterns").status_code == 200
    assert client.get("/api/session").json()["signed_in"] is True


def test_sign_in_needs_the_request_header(env_app):
    response = TestClient(env_app).post("/api/session", json={"password": "hoop"})

    assert response.status_code == 403


def test_cookie_is_secure_behind_an_https_proxy(env_app):
    response = browser(env_app).post(
        "/api/session", json={"password": "hoop"}, headers={"X-Forwarded-Proto": "https"}
    )

    assert "Secure" in response.headers["set-cookie"]


def test_cookie_is_secure_over_https(env_app):
    response = sign_in(browser(env_app, base_url="https://testserver"))

    assert "Secure" in response.headers["set-cookie"]


def test_sixth_wrong_attempt_within_a_minute_is_too_many(env_app, clock):
    client = browser(env_app)
    for _ in range(5):
        assert sign_in(client, "loop").status_code == 401
        clock.advance(seconds=5)

    response = sign_in(client, "loop")

    assert response.status_code == 429
    assert response.json() == {
        "error": {"code": "too_many_attempts", "params": {"retry_after_seconds": 35}}
    }
    assert response.headers["retry-after"] == "35"


def test_right_password_waits_until_the_window_has_passed(env_app, clock):
    client = browser(env_app)
    for _ in range(5):
        sign_in(client, "loop")

    assert sign_in(client).status_code == 429
    clock.advance(seconds=59)
    assert sign_in(client).status_code == 429
    clock.advance(seconds=1)
    assert sign_in(client).status_code == 204


def test_attempts_are_counted_for_the_whole_instance(env_app):
    for _ in range(5):
        sign_in(browser(env_app), "loop")

    assert sign_in(browser(env_app)).status_code == 429


def test_attempts_are_counted_per_app(env_config, clock, env_app):
    for _ in range(5):
        sign_in(browser(env_app), "loop")

    other_app = create_app(env_config, start_worker=False, clock=clock)

    assert sign_in(browser(other_app)).status_code == 204


def test_attempts_count_from_their_start(clock):
    limiter = SignInLimiter()
    for _ in range(5):
        assert limiter.start_attempt(clock()) is None

    assert limiter.start_attempt(clock()) == 60
    limiter.forget_attempt(clock())
    assert limiter.start_attempt(clock()) is None


def test_unused_session_ends_after_a_year(env_app, clock):
    client = signed_in_browser(env_app)

    clock.advance(days=366)

    assert client.get("/api/patterns").status_code == 401
    assert client.get("/api/session").json()["signed_in"] is False


def test_restart_deletes_expired_sessions(env_config, env_app, clock):
    signed_in_browser(env_app)
    clock.advance(days=366)

    with TestClient(create_app(env_config, start_worker=False, clock=clock)):
        assert session_count(env_config) == 0


def test_used_session_lasts(env_app, clock):
    client = signed_in_browser(env_app)

    clock.advance(days=300)
    assert client.get("/api/patterns").status_code == 200
    clock.advance(days=300)

    assert client.get("/api/patterns").status_code == 200


def test_password_set_in_the_settings_closes_the_api(open_app):
    owner = browser(open_app)

    response = owner.put("/api/settings/password", json={"password": "hoop"})

    assert response.status_code == 200
    assert response.json()["password"] == {"set": True, "locked_by_env": False}
    assert browser(open_app).get("/api/patterns").status_code == 401
    assert owner.get("/api/patterns").status_code == 200
    assert owner.get("/api/session").json()["password_source"] == "settings"
    assert signed_in_browser(open_app).get("/api/patterns").status_code == 200


def test_changed_password_signs_other_browsers_out(open_app):
    owner = browser(open_app)
    owner.put("/api/settings/password", json={"password": "hoop"})
    other = signed_in_browser(open_app)

    owner.put("/api/settings/password", json={"password": "loop"})

    assert other.get("/api/patterns").status_code == 401
    assert owner.get("/api/patterns").status_code == 200
    assert sign_in(browser(open_app), "hoop").status_code == 401
    assert sign_in(browser(open_app), "loop").status_code == 204


def test_removed_password_opens_the_api(open_app, config):
    owner = browser(open_app)
    owner.put("/api/settings/password", json={"password": "hoop"})
    signed_in_browser(open_app)

    response = owner.delete("/api/settings/password")

    assert response.status_code == 200
    assert response.json()["password"] == {"set": False, "locked_by_env": False}
    assert browser(open_app).get("/api/patterns").status_code == 200
    assert browser(open_app).get("/api/session").json()["password_required"] is False
    assert session_count(config) == 0


@pytest.mark.parametrize("password", ["", " ", "   \t", "x" * 201])
def test_unusable_password_is_rejected(open_app, password):
    client = browser(open_app)

    response = client.put("/api/settings/password", json={"password": password})

    assert response.status_code == 422
    assert client.get("/api/session").json()["password_required"] is False


@pytest.mark.parametrize("password", ["x", " x ", "x" * 200])
def test_password_of_one_to_two_hundred_characters_is_accepted(open_app, password):
    owner = browser(open_app)

    assert owner.put("/api/settings/password", json={"password": password}).status_code == 200
    assert sign_in(browser(open_app), password).status_code == 204


def test_environment_password_locks_the_setting(env_app):
    client = signed_in_browser(env_app)
    locked = {"error": {"code": "password_locked", "params": {}}}

    put = client.put("/api/settings/password", json={"password": "loop"})
    delete = client.delete("/api/settings/password")

    assert (put.status_code, put.json()) == (409, locked)
    assert (delete.status_code, delete.json()) == (409, locked)
    assert sign_in(browser(env_app), "loop").status_code == 401


def test_new_environment_password_ends_old_sessions(env_config, clock):
    with TestClient(create_app(env_config, start_worker=False, clock=clock)) as first:
        cookie = first.post(
            "/api/session", json={"password": "hoop"}, headers=REQUEST_HEADERS
        ).cookies[SESSION_COOKIE]

    restarted = create_app(replace(env_config, password="loop"), start_worker=False, clock=clock)
    with TestClient(restarted, cookies={SESSION_COOKIE: cookie}) as client:
        assert client.get("/api/patterns").status_code == 401


def test_same_environment_password_keeps_sessions(env_config, clock):
    with TestClient(create_app(env_config, start_worker=False, clock=clock)) as first:
        cookie = first.post(
            "/api/session", json={"password": "hoop"}, headers=REQUEST_HEADERS
        ).cookies[SESSION_COOKIE]

    restarted = create_app(env_config, start_worker=False, clock=clock)
    with TestClient(restarted, cookies={SESSION_COOKIE: cookie}) as client:
        assert client.get("/api/patterns").status_code == 200


def test_removed_environment_password_ends_old_sessions(env_config, clock):
    with TestClient(create_app(env_config, start_worker=False, clock=clock)) as first:
        cookie = first.post(
            "/api/session", json={"password": "hoop"}, headers=REQUEST_HEADERS
        ).cookies[SESSION_COOKIE]
    restarted = create_app(replace(env_config, password=None), start_worker=False, clock=clock)
    with TestClient(restarted, headers=REQUEST_HEADERS) as client:
        client.put("/api/settings/password", json={"password": "hoop"})

    assert session_count(env_config) == 1
    with TestClient(restarted, cookies={SESSION_COOKIE: cookie}) as client:
        assert client.get("/api/patterns").status_code == 401


def test_password_set_in_the_settings_survives_a_restart(config, clock):
    with TestClient(create_app(config, start_worker=False, clock=clock)) as first:
        cookie = first.put(
            "/api/settings/password", json={"password": "hoop"}, headers=REQUEST_HEADERS
        ).cookies[SESSION_COOKIE]

    restarted = create_app(config, start_worker=False, clock=clock)
    with TestClient(restarted, cookies={SESSION_COOKIE: cookie}) as client:
        assert client.get("/api/patterns").status_code == 200
    with TestClient(restarted) as client:
        assert client.get("/api/patterns").status_code == 401


def stored_password_hash(config) -> object:
    conn = connect(config.data_dir / "hoopshelf.db")
    try:
        row = conn.execute("SELECT value FROM settings WHERE key = 'password_hash'").fetchone()
        return json.loads(row["value"]) if row else None
    finally:
        conn.close()


def test_environment_password_replaces_the_one_set_in_the_settings(config, clock):
    with TestClient(create_app(config, start_worker=False, clock=clock)) as first:
        cookie = first.put(
            "/api/settings/password", json={"password": "lost"}, headers=REQUEST_HEADERS
        ).cookies[SESSION_COOKIE]

    rescued = create_app(replace(config, password="rescue"), start_worker=False, clock=clock)
    with TestClient(rescued, cookies={SESSION_COOKIE: cookie}) as client:
        assert client.get("/api/patterns").status_code == 401
    with TestClient(rescued, headers=REQUEST_HEADERS) as client:
        assert sign_in(client, "lost").status_code == 401
        assert sign_in(client, "rescue").status_code == 204
    assert stored_password_hash(config) is None

    reopened = create_app(config, start_worker=False, clock=clock)
    with TestClient(reopened) as client:
        assert client.get("/api/session").json()["password_required"] is False
        assert client.get("/api/patterns").status_code == 200


def test_reset_ends_all_sessions_and_keeps_the_password_fingerprint(env_config, clock):
    e2e_config = replace(env_config, e2e=True)
    with TestClient(create_app(e2e_config, start_worker=False, clock=clock)) as first:
        first.headers.update(REQUEST_HEADERS)
        assert sign_in(first).status_code == 204
        assert first.post("/api/testing/reset").status_code == 204
        assert first.get("/api/patterns").status_code == 401
        assert sign_in(first).status_code == 204
        cookie = first.cookies[SESSION_COOKIE]

    restarted = create_app(e2e_config, start_worker=False, clock=clock)
    with TestClient(restarted, cookies={SESSION_COOKIE: cookie}) as client:
        assert client.get("/api/patterns").status_code == 200


def test_reset_removes_the_password_set_in_the_settings(config, clock):
    e2e_config = replace(config, e2e=True)
    with TestClient(create_app(e2e_config, start_worker=False, clock=clock)) as client:
        client.headers.update(REQUEST_HEADERS)
        client.put("/api/settings/password", json={"password": "hoop"})

        assert client.post("/api/testing/reset").status_code == 204

        assert browser(client.app).get("/api/patterns").status_code == 200
    assert session_count(config) == 0


def test_frontend_files_stay_open(env_config, tmp_path):
    frontend_dir = tmp_path / "frontend"
    frontend_dir.mkdir()
    (frontend_dir / "index.html").write_text("<title>shell</title>")
    app = create_app(replace(env_config, frontend_dir=frontend_dir), start_worker=False)

    with TestClient(app) as client:
        response = client.get("/patterns/12", headers={"accept": "text/html"})

    assert response.status_code == 200
    assert "shell" in response.text


def _all_api_routes() -> list[APIRoute]:
    app = create_app(
        Config(
            data_dir=Path("unused"),
            library_dir=Path("unused"),
            frontend_dir=None,
            password="hoop",
            max_upload_bytes=1,
            e2e=True,
        )
    )
    routers = [*API_ROUTERS, testing.router]
    routes = [*(route for router in routers for route in router.routes), *app.routes]
    return [route for route in routes if isinstance(route, APIRoute)]


def _all_api_requests() -> list:
    return [
        pytest.param(method, re.sub(r"\{[^}]+\}", "1", route.path), id=f"{method} {route.path}")
        for route in _all_api_routes()
        if is_api_path(route.path)
        for method in sorted(route.methods)
        if (method, route.path) not in OPEN_API_ROUTES
    ]


ALL_API_REQUESTS = _all_api_requests()


def test_every_api_route_is_listed():
    routes = {request.id for request in ALL_API_REQUESTS}

    assert {"GET /api/patterns", "POST /api/testing/reset", "GET /api/{rest:path}"} <= routes
    assert len(routes) > 30


def test_only_health_session_and_the_fake_release_are_open():
    assert OPEN_API_ROUTES == {
        ("GET", "/api/health"),
        ("HEAD", "/api/health"),
        ("GET", "/api/session"),
        ("HEAD", "/api/session"),
        ("POST", "/api/session"),
        ("GET", "/api/testing/latest-release"),
    }


def test_fake_release_is_open_but_not_changeable_without_a_session(env_config):
    app = create_app(replace(env_config, e2e=True), start_worker=False)
    with TestClient(app, headers=REQUEST_HEADERS) as client:
        read = client.get("/api/testing/latest-release")
        change = client.put("/api/testing/latest-release", json={"tag_name": "v9.9.9"})

    assert read.status_code == 200
    assert change.status_code == 401


@pytest.mark.parametrize(("method", "path"), ALL_API_REQUESTS)
def test_every_other_api_route_needs_a_session(env_config, method, path):
    app = create_app(replace(env_config, e2e=True), start_worker=False)
    with TestClient(app, headers=REQUEST_HEADERS) as client:
        response = client.request(method, path)

    assert response.status_code == 401
    if method != "HEAD":
        assert response.json() == SIGN_IN_REQUIRED


def test_route_added_later_needs_a_session(env_config):
    app = create_app(env_config, start_worker=False)
    app.add_api_route("/api/later", lambda: {"secret": True}, methods=["GET"])

    with TestClient(app) as client:
        response = client.get("/api/later")

    assert response.status_code == 401
    assert "secret" not in response.text


def test_websocket_on_an_api_path_needs_a_session(env_config):
    app = create_app(env_config, start_worker=False)

    async def echo(websocket: WebSocket) -> None:
        await websocket.accept()
        await websocket.send_text("secret")
        await websocket.close()

    app.add_api_websocket_route("/api/socket", echo)

    with (
        TestClient(app) as client,
        pytest.raises(WebSocketDisconnect) as refused,
        client.websocket_connect("/api/socket") as websocket,
    ):
        websocket.receive_text()

    assert refused.value.code == 1008


@pytest.mark.parametrize("path", ["/api/health", "/api/session"])
def test_head_of_health_and_session_needs_no_session(env_app, path):
    assert browser(env_app).head(path).status_code != 401


def token_of(response) -> str:
    return response.cookies[SESSION_COOKIE]


def session_cookies(response) -> list[str]:
    return [
        value
        for value in response.headers.get_list("set-cookie")
        if value.startswith(f"{SESSION_COOKIE}=")
    ]


def with_cookie(token: str) -> dict[str, str]:
    """Sends the cookie by hand, so the test client's own cookie expiry plays no part."""
    return {"cookie": f"{SESSION_COOKIE}={token}"}


@pytest.mark.parametrize("path", ["/api/patterns", "/api/session"])
def test_use_after_an_hour_issues_the_cookie_again(env_app, clock, path):
    token = token_of(sign_in(browser(env_app)))
    client = TestClient(env_app)

    clock.advance(minutes=59)
    assert session_cookies(client.get(path, headers=with_cookie(token))) == []

    clock.advance(minutes=2)
    response = client.get(path, headers=with_cookie(token))

    [cookie] = session_cookies(response)
    assert cookie.startswith(f"{SESSION_COOKIE}={token};")
    assert f"Max-Age={ONE_YEAR_SECONDS}" in cookie
    assert "HttpOnly" in cookie
    assert "SameSite=lax" in cookie
    assert "Path=/" in cookie
    assert "Secure" not in cookie
    assert session_cookies(client.get(path, headers=with_cookie(token))) == []


@pytest.mark.parametrize("path", ["/api/patterns", "/api/session"])
def test_cookie_issued_again_behind_an_https_proxy_is_secure(env_app, clock, path):
    token = token_of(sign_in(browser(env_app)))
    clock.advance(hours=2)

    response = TestClient(env_app).get(
        path, headers={**with_cookie(token), "X-Forwarded-Proto": "https"}
    )

    [cookie] = session_cookies(response)
    assert "Secure" in cookie


def test_session_used_every_few_months_outlives_its_first_cookie(env_app, clock):
    token = token_of(sign_in(browser(env_app)))
    client = TestClient(env_app)

    for _ in range(3):
        clock.advance(days=300)
        response = client.get("/api/patterns", headers=with_cookie(token))
        assert response.status_code == 200
        assert f"Max-Age={ONE_YEAR_SECONDS}" in session_cookies(response)[0]


def test_new_password_after_an_hour_keeps_only_the_new_cookie(open_app, clock):
    owner = browser(open_app)
    old_token = token_of(owner.put("/api/settings/password", json={"password": "hoop"}))
    clock.advance(hours=2)

    response = owner.put(
        "/api/settings/password", json={"password": "loop"}, headers=with_cookie(old_token)
    )

    [cookie] = session_cookies(response)
    new_token = token_of(response)
    assert new_token != old_token
    assert cookie.startswith(f"{SESSION_COOKIE}={new_token};")
    assert (
        TestClient(open_app).get("/api/patterns", headers=with_cookie(new_token)).status_code == 200
    )


def test_removed_password_after_an_hour_only_clears_the_cookie(open_app, clock):
    owner = browser(open_app)
    token = token_of(owner.put("/api/settings/password", json={"password": "hoop"}))
    clock.advance(hours=2)

    response = owner.delete("/api/settings/password", headers=with_cookie(token))

    [cookie] = session_cookies(response)
    assert cookie.startswith(f'{SESSION_COOKIE}="";')


def test_open_instance_skips_the_session_check(open_app, monkeypatch):
    client = browser(open_app)
    assert client.get("/api/patterns").status_code == 200

    def no_connection(*args):
        raise AssertionError("The session check opened a connection")

    monkeypatch.setattr(security, "connect", no_connection)

    assert client.get("/api/patterns").status_code == 200


def test_route_uses_the_connection_of_the_session_check(env_app, monkeypatch):
    client = signed_in_browser(env_app)

    def no_connection(*args):
        raise AssertionError("The route opened a second connection")

    monkeypatch.setattr(deps, "connect", no_connection)

    assert client.get("/api/patterns").status_code == 200


def test_password_set_after_the_app_was_open_closes_it(open_app):
    assert browser(open_app).get("/api/patterns").status_code == 200

    browser(open_app).put("/api/settings/password", json={"password": "hoop"})

    assert browser(open_app).get("/api/patterns").status_code == 401


def test_open_answer_stored_by_a_parallel_request_lets_the_request_pass(open_app, config):
    """The middleware found no answer yet, and a parallel request stored "open" before this
    request's own check ran."""
    state = open_app.state.password_state
    state.forget()
    state.remember(state.generation, False)
    scope = {
        "type": "http",
        "method": "GET",
        "path": "/api/patterns",
        "headers": [],
        "app": open_app,
    }
    conn = connect(config.data_dir / "hoopshelf.db")
    try:
        assert security.check_access(conn, HTTPConnection(scope)) is SessionUse.VALID
    finally:
        conn.close()


def test_password_state_keeps_no_answer_from_before_a_change():
    state = PasswordState()
    generation = state.generation

    state.forget()
    state.remember(generation, False)

    assert state.active is None
    state.remember(state.generation, True)
    assert state.active is True


def test_fingerprint_without_salt_from_an_older_version_ends_sessions_once(env_config, clock):
    with TestClient(create_app(env_config, start_worker=False, clock=clock)) as first:
        token = token_of(
            first.post("/api/session", json={"password": "hoop"}, headers=REQUEST_HEADERS)
        )
    conn = connect(env_config.data_dir / "hoopshelf.db")
    try:
        with transaction(conn):
            conn.execute(
                "UPDATE settings SET value = ? WHERE key = ?",
                (json.dumps("env:c29tZSBvbGQga2V5"), FINGERPRINT_KEY),
            )
    finally:
        conn.close()

    with TestClient(create_app(env_config, start_worker=False, clock=clock)) as client:
        assert client.get("/api/patterns", headers=with_cookie(token)).status_code == 401
        token = token_of(sign_in(browser(client.app)))

    with TestClient(create_app(env_config, start_worker=False, clock=clock)) as client:
        assert client.get("/api/patterns", headers=with_cookie(token)).status_code == 200
