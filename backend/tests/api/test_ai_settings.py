import json

import pytest

from tests.ai.fake_service import FakeAiService, closed_port_url

ENDPOINT = "https://inference.example.test/v1/chat/completions"


def patch_ai(client, **fields):
    return client.patch("/api/settings", json={"ai": fields})


def ai_of(client) -> dict:
    return client.get("/api/settings").json()["ai"]


def assert_error(response, status_code: int, code: str) -> None:
    assert response.status_code == status_code, response.json()
    assert response.json()["error"]["code"] == code


def test_all_fields_round_trip_without_the_key(client):
    response = patch_ai(
        client,
        enabled=True,
        endpoint_url=ENDPOINT,
        api_key="sk-test-0123456789abcd",
        extra_params={"model": "Qwen/Qwen4-35B-A3B", "reasoning_effort": "none"},
    )

    assert response.status_code == 200, response.json()
    expected = {
        "enabled": True,
        "endpoint_url": ENDPOINT,
        "api_key_set": True,
        "api_key_last4": "abcd",
        "extra_params": {"model": "Qwen/Qwen4-35B-A3B", "reasoning_effort": "none"},
    }
    assert response.json()["ai"] == expected
    assert ai_of(client) == expected
    assert "sk-test" not in client.get("/api/settings").text


def test_a_short_key_shows_no_last_four(client):
    patch_ai(client, api_key="12345678")

    assert ai_of(client)["api_key_set"] is True
    assert ai_of(client)["api_key_last4"] is None


def test_a_key_left_out_stays_and_an_empty_one_clears_it(client):
    patch_ai(client, endpoint_url=ENDPOINT, api_key="sk-test-0123456789abcd")

    patch_ai(client, enabled=True, extra_params={"model": "m"})
    assert ai_of(client)["api_key_last4"] == "abcd"

    patch_ai(client, api_key="")
    assert ai_of(client)["api_key_set"] is False
    assert ai_of(client)["api_key_last4"] is None


def test_fields_left_out_stay(client):
    patch_ai(client, enabled=True, endpoint_url=ENDPOINT, extra_params={"model": "m"})

    patch_ai(client, enabled=False)

    assert ai_of(client) == {
        "enabled": False,
        "endpoint_url": ENDPOINT,
        "api_key_set": False,
        "api_key_last4": None,
        "extra_params": {"model": "m"},
    }


def test_other_settings_stay_when_only_ai_changes(client):
    client.patch("/api/settings", json={"preferred_format": "EXP", "language": "de"})

    patch_ai(client, endpoint_url=ENDPOINT)

    body = client.get("/api/settings").json()
    assert (body["preferred_format"], body["language"]) == ("EXP", "de")


def test_extra_params_may_come_as_json_text(client):
    response = patch_ai(client, extra_params='{"model": "m", "temperature": 0.2}')

    assert response.status_code == 200, response.json()
    assert ai_of(client)["extra_params"] == {"model": "m", "temperature": 0.2}


def test_empty_extra_params_clear_them(client):
    patch_ai(client, extra_params={"model": "m"})

    patch_ai(client, extra_params={})

    assert ai_of(client)["extra_params"] is None


@pytest.mark.parametrize(
    "extra_params", ["[1]", [1], "not json", 5, '{"temperature": NaN}', "null", True]
)
def test_extra_params_must_be_a_json_object(client, extra_params):
    patch_ai(client, extra_params={"model": "kept"})

    response = patch_ai(client, extra_params=extra_params)

    assert_error(response, 422, "invalid_extra_params")
    assert ai_of(client)["extra_params"] == {"model": "kept"}


@pytest.mark.parametrize(
    "endpoint_url",
    [
        "https://user:secret@ai.example.test/v1",
        "https://user@ai.example.test/v1",
        "https://@ai.example.test/v1",
        "ftp://x",
        "x",
        "https://",
        "http:///path",
        "https://host:99999/",
        "https://exa mple.test/",
        "javascript:alert(1)",
        "https://example.test/a\nb",
    ],
)
def test_the_endpoint_must_be_an_http_url(client, endpoint_url):
    response = patch_ai(client, endpoint_url=endpoint_url)

    assert_error(response, 422, "invalid_endpoint_url")
    assert ai_of(client)["endpoint_url"] is None


DEEP_JSON = '{"a":' * 3000 + "1" + "}" * 3000


@pytest.mark.parametrize(
    "extra_params",
    [DEEP_JSON, json.loads(DEEP_JSON), {"model": "x" * 16 * 1024}],
    ids=["deep text", "deep object", "too large"],
)
def test_extra_params_too_deep_or_too_large_are_refused(client, extra_params):
    assert_error(patch_ai(client, extra_params=extra_params), 422, "invalid_extra_params")
    assert_error(
        client.post(
            "/api/settings/ai/test", json={"endpoint_url": ENDPOINT, "extra_params": extra_params}
        ),
        422,
        "invalid_extra_params",
    )


def nested(depth: int) -> dict:
    value: object = 1
    for _ in range(depth):
        value = {"a": value}
    return value


@pytest.mark.parametrize("as_text", [False, True], ids=["object", "text"])
@pytest.mark.parametrize("depth", [33, 300])
def test_extra_params_nested_too_deep_are_refused(client, depth, as_text):
    extra_params = json.dumps(nested(depth)) if as_text else nested(depth)

    assert_error(patch_ai(client, extra_params=extra_params), 422, "invalid_extra_params")
    response = client.get("/api/settings")
    assert response.status_code == 200
    assert response.json()["ai"]["extra_params"] is None


@pytest.mark.parametrize("as_text", [False, True], ids=["object", "text"])
def test_extra_params_nested_up_to_the_limit_round_trip(client, as_text):
    extra_params = json.dumps(nested(32)) if as_text else nested(32)

    response = patch_ai(client, extra_params=extra_params)

    assert response.status_code == 200, response.json()
    assert ai_of(client)["extra_params"] == nested(32)


def test_extra_params_up_to_the_size_limit_are_fine(client):
    response = patch_ai(client, extra_params={"model": "x" * (16 * 1024 - 20)})

    assert response.status_code == 200, response.json()


def test_a_plain_http_endpoint_in_the_home_network_is_fine(client):
    response = patch_ai(client, endpoint_url="http://192.168.1.20:11434/v1/chat/completions")

    assert response.status_code == 200, response.json()


def test_enabling_needs_an_endpoint(client):
    assert_error(patch_ai(client, enabled=True), 422, "ai_endpoint_required")
    assert ai_of(client)["enabled"] is False


def test_the_endpoint_cannot_be_removed_while_ai_is_on(client):
    patch_ai(client, enabled=True, endpoint_url=ENDPOINT)

    assert_error(patch_ai(client, endpoint_url=""), 422, "ai_endpoint_required")

    patch_ai(client, enabled=False, endpoint_url="")
    assert ai_of(client)["endpoint_url"] is None


@pytest.mark.parametrize("api_key", ["schlüssel-1234", "key\nwith-newline", "tab\tkey", "\x00"])
def test_a_key_that_cannot_be_sent_as_a_header_is_refused(client, api_key):
    assert_error(patch_ai(client, api_key=api_key), 422, "invalid_api_key")
    assert ai_of(client)["api_key_set"] is False


def test_unknown_ai_fields_are_refused(client):
    response = patch_ai(client, model="m")

    assert response.status_code == 422


class TestConnectionTest:
    def check(self, client, **fields):
        return client.post("/api/settings/ai/test", json=fields)

    def test_reports_ok_against_a_working_service(self, client, ai_service):
        response = self.check(client, endpoint_url=ai_service.url, api_key="sk-unsaved-key")

        assert response.status_code == 200, response.json()
        body = response.json()
        assert body["ok"] is True
        assert body["error_code"] is None
        assert isinstance(body["latency_ms"], int)
        assert ai_service.requests[0]["headers"]["Authorization"] == "Bearer sk-unsaved-key"

    def test_unsaved_values_are_not_stored(self, client, ai_service):
        self.check(client, enabled=True, endpoint_url=ai_service.url, api_key="sk-unsaved-key")

        assert ai_of(client) == {
            "enabled": False,
            "endpoint_url": None,
            "api_key_set": False,
            "api_key_last4": None,
            "extra_params": None,
        }

    def test_stored_values_fill_the_fields_left_out(self, client, ai_service):
        patch_ai(
            client, endpoint_url=ai_service.url, api_key="sk-stored-key", extra_params={"a": 1}
        )

        response = self.check(client)

        assert response.json()["ok"] is True
        [request] = ai_service.requests
        assert request["headers"]["Authorization"] == "Bearer sk-stored-key"
        assert request["body"]["a"] == 1

    def test_reports_unreachable_for_a_closed_port(self, client):
        response = self.check(client, endpoint_url=closed_port_url())

        assert response.status_code == 200
        assert response.json() == {
            "ok": False,
            "latency_ms": None,
            "error_code": "unreachable",
            "status": None,
        }

    def test_reports_the_status_of_a_refusal(self, client, ai_service):
        ai_service.status = 401

        response = self.check(client, endpoint_url=ai_service.url)

        assert response.json()["error_code"] == "http_error"
        assert response.json()["status"] == 401

    def test_needs_an_endpoint(self, client):
        assert_error(self.check(client), 422, "ai_endpoint_required")

    def test_checks_the_fields_like_saving_does(self, client):
        assert_error(self.check(client, endpoint_url="ftp://x"), 422, "invalid_endpoint_url")
        assert_error(
            self.check(client, endpoint_url="https://u:p@ai.example.test/"),
            422,
            "invalid_endpoint_url",
        )
        assert_error(
            self.check(client, endpoint_url=ENDPOINT, extra_params="[1]"),
            422,
            "invalid_extra_params",
        )
        assert_error(
            self.check(client, endpoint_url=ENDPOINT, api_key="schlüssel"), 422, "invalid_api_key"
        )


class TestKeyBoundToItsEndpoint:
    """A stored key only ever goes to the origin it was saved for."""

    STORED_KEY = "sk-stored-0123456789"

    @pytest.fixture
    def other_service(self):
        service = FakeAiService()
        service.start()
        yield service
        service.stop()

    @pytest.fixture
    def stored(self, client, ai_service):
        response = patch_ai(
            client, enabled=True, endpoint_url=ai_service.url, api_key=self.STORED_KEY
        )
        assert response.status_code == 200, response.json()

    def authorizations(self, service: FakeAiService) -> list[str | None]:
        return [request["headers"].get("Authorization") for request in service.requests]

    def test_moving_the_endpoint_to_another_origin_clears_the_key(
        self, client, stored, other_service
    ):
        response = patch_ai(client, endpoint_url=other_service.url)

        assert response.status_code == 200, response.json()
        assert response.json()["ai"]["api_key_set"] is False
        assert ai_of(client)["api_key_last4"] is None

    def test_the_other_origin_never_receives_the_stored_key_after_saving(
        self, client, stored, other_service, uploaded
    ):
        patch_ai(client, endpoint_url=other_service.url)
        pattern_id = uploaded("fox")
        client.post(f"/api/patterns/{pattern_id}/suggestions")
        client.app.state.worker.run_pending()
        client.post("/api/settings/ai/test", json={})

        assert len(other_service.requests) == 3
        assert self.authorizations(other_service) == [None, None, None]

    def test_the_connection_test_sends_no_key_to_another_origin(
        self, client, stored, ai_service, other_service
    ):
        response = client.post("/api/settings/ai/test", json={"endpoint_url": other_service.url})

        assert response.json()["ok"] is True
        assert self.authorizations(other_service) == [None]
        assert ai_of(client)["api_key_set"] is True
        assert ai_of(client)["endpoint_url"] == ai_service.url

    def test_a_new_path_on_the_same_origin_keeps_the_key(self, client, stored, ai_service):
        same_origin = ai_service.url.replace("/v1/chat/completions", "/other/path")

        patch_ai(client, endpoint_url=same_origin)
        client.post("/api/settings/ai/test", json={})

        assert ai_of(client)["api_key_last4"] == "6789"
        assert self.authorizations(ai_service) == [f"Bearer {self.STORED_KEY}"]

    def test_the_connection_test_on_a_new_path_of_the_same_origin_sends_the_key(
        self, client, stored, ai_service
    ):
        same_origin = ai_service.url.replace("/v1/chat/completions", "/other/path")

        client.post("/api/settings/ai/test", json={"endpoint_url": same_origin})

        assert self.authorizations(ai_service) == [f"Bearer {self.STORED_KEY}"]

    def test_a_key_sent_with_the_new_endpoint_is_used(self, client, stored, other_service):
        patch_ai(client, endpoint_url=other_service.url, api_key="sk-other-abcdefghij")
        client.post("/api/settings/ai/test", json={})
        client.post(
            "/api/settings/ai/test",
            json={"endpoint_url": other_service.url, "api_key": "sk-unsaved-key"},
        )

        assert ai_of(client)["api_key_last4"] == "ghij"
        assert self.authorizations(other_service) == [
            "Bearer sk-other-abcdefghij",
            "Bearer sk-unsaved-key",
        ]

    @pytest.mark.parametrize(
        ("before", "after"),
        [
            ("https://ai.example.test/v1", "https://AI.Example.test:443/v2"),
            ("http://ai.example.test:80/v1", "HTTP://ai.example.test/v2"),
        ],
    )
    def test_default_ports_and_case_name_the_same_origin(self, client, before, after):
        patch_ai(client, endpoint_url=before, api_key=self.STORED_KEY)

        patch_ai(client, endpoint_url=after)

        assert ai_of(client)["api_key_set"] is True

    @pytest.mark.parametrize(
        "after",
        [
            "http://ai.example.test/v1",
            "https://ai.example.test:8443/v1",
            "https://evil.example.test/v1",
            "https://ai.example.test.evil.test/v1",
            "",
        ],
    )
    def test_scheme_port_or_host_changes_clear_the_key(self, client, after):
        patch_ai(client, endpoint_url="https://ai.example.test/v1", api_key=self.STORED_KEY)

        patch_ai(client, endpoint_url=after)

        assert ai_of(client)["api_key_set"] is False

    def test_a_key_stored_without_an_endpoint_is_not_sent_to_a_new_one(self, client, other_service):
        patch_ai(client, api_key=self.STORED_KEY)

        client.post("/api/settings/ai/test", json={"endpoint_url": other_service.url})
        patch_ai(client, endpoint_url=other_service.url)

        assert self.authorizations(other_service) == [None]
        assert ai_of(client)["api_key_set"] is False
