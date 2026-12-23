import gzip
import json
import time

import httpx2
import pytest

from hoopshelf.ai import client
from hoopshelf.ai.client import AiConfig, AiError, ConnectionTest, Suggestion
from tests.ai.fake_service import DEFAULT_SUGGESTION, mock_transport
from tests.ai.test_prompt import make_request

ENDPOINT = "https://ai.example.test/custom/path?x=1"
REPLY = {"title": "Rose", "category": "Flowers", "tags": ["rose", "floral"]}


def make_config(**overrides) -> AiConfig:
    fields = {"endpoint_url": ENDPOINT, "api_key": "secret", "extra_params": {"model": "m"}}
    return AiConfig(**{**fields, **overrides})


def chat_reply(content: str | None, finish_reason: str = "stop") -> dict:
    return {"choices": [{"message": {"content": content}, "finish_reason": finish_reason}]}


def json_reply(payload: dict = REPLY) -> httpx2.Response:
    return httpx2.Response(200, json=chat_reply(json.dumps(payload)))


class Recorder:
    def __init__(self, *responses: httpx2.Response | Exception):
        self.responses = list(responses)
        self.requests: list[httpx2.Request] = []
        self.transport = mock_transport(self.handle)

    def handle(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response

    def body(self, index: int = 0) -> dict:
        return json.loads(self.requests[index].content)


def suggest(recorder: Recorder, config: AiConfig | None = None, **request_overrides):
    return client.request_suggestions(
        config or make_config(), make_request(**request_overrides), transport=recorder.transport
    )


def test_normal_answer_yields_the_suggestion():
    assert suggest(Recorder(json_reply())) == Suggestion("Rose", "Flowers", ("rose", "floral"))


def test_posts_to_the_endpoint_exactly_as_entered_with_json_content_type():
    recorder = Recorder(json_reply())
    suggest(recorder)
    request = recorder.requests[0]
    assert request.method == "POST"
    assert str(request.url) == ENDPOINT
    assert request.headers["content-type"] == "application/json"


def test_bearer_header_is_sent_with_a_key():
    recorder = Recorder(json_reply())
    suggest(recorder)
    assert recorder.requests[0].headers["authorization"] == "Bearer secret"


def test_bearer_header_is_absent_without_a_key():
    recorder = Recorder(json_reply())
    suggest(recorder, make_config(api_key=""))
    assert "authorization" not in recorder.requests[0].headers


def test_extra_params_are_part_of_the_body():
    recorder = Recorder(json_reply())
    suggest(recorder, make_config(extra_params={"model": "qwen", "temperature": 0.2}))
    assert recorder.body()["model"] == "qwen"
    assert recorder.body()["temperature"] == 0.2


def test_refused_request_with_images_is_retried_once_without_images():
    recorder = Recorder(httpx2.Response(400, text="no images"), json_reply())
    assert suggest(recorder).title == "Rose"
    assert len(recorder.requests) == 2
    assert "image_url" in recorder.requests[0].content.decode()
    assert "image_url" not in recorder.requests[1].content.decode()


def test_refusal_without_images_raises_http_error():
    recorder = Recorder(httpx2.Response(400, text="bad"))
    with pytest.raises(AiError) as raised:
        suggest(recorder, images_jpeg=())
    assert raised.value.code == "http_error"
    assert raised.value.params == {"status": 400}
    assert len(recorder.requests) == 1


def test_refusal_after_the_retry_reports_the_first_refusal_and_keeps_the_retry_as_its_cause():
    recorder = Recorder(httpx2.Response(400), httpx2.Response(422))
    with pytest.raises(AiError) as raised:
        suggest(recorder)
    assert raised.value.params == {"status": 400}
    assert isinstance(raised.value.__cause__, AiError)
    assert raised.value.__cause__.params == {"status": 422}


@pytest.mark.parametrize("status", [401, 403, 429])
def test_auth_and_rate_limit_refusals_are_not_retried(status):
    recorder = Recorder(httpx2.Response(status, text="plain text body"))
    with pytest.raises(AiError) as raised:
        suggest(recorder)
    assert raised.value.code == "http_error"
    assert raised.value.params == {"status": status}
    assert len(recorder.requests) == 1


def test_server_errors_are_not_retried():
    recorder = Recorder(httpx2.Response(500))
    with pytest.raises(AiError) as raised:
        suggest(recorder)
    assert raised.value.params == {"status": 500}
    assert len(recorder.requests) == 1


def test_redirect_is_not_followed():
    recorder = Recorder(httpx2.Response(302, headers={"location": "https://other.test/"}))
    with pytest.raises(AiError) as raised:
        suggest(recorder)
    assert raised.value.code == "http_error"
    assert raised.value.params == {"status": 302}
    assert len(recorder.requests) == 1


def test_connect_error_is_unreachable():
    with pytest.raises(AiError) as raised:
        suggest(Recorder(httpx2.ConnectError("refused")))
    assert raised.value.code == "unreachable"


def test_read_timeout_is_a_timeout():
    with pytest.raises(AiError) as raised:
        suggest(Recorder(httpx2.ReadTimeout("slow")))
    assert raised.value.code == "timeout"


def test_an_answer_that_trickles_in_ends_at_the_deadline(ai_service, monkeypatch):
    monkeypatch.setattr(client, "REQUEST_DEADLINE_SECONDS", 1.0)
    ai_service.trickle_seconds = 0.1
    started = time.monotonic()

    with pytest.raises(AiError) as raised:
        client.request_suggestions(make_config(endpoint_url=ai_service.url), make_request())

    assert raised.value.code == "timeout"
    assert time.monotonic() - started < 3
    assert len(ai_service.requests) == 1


def test_an_answer_within_the_deadline_is_read_in_full(ai_service, monkeypatch):
    monkeypatch.setattr(client, "REQUEST_DEADLINE_SECONDS", 10.0)
    ai_service.trickle_seconds = 0.001

    suggestion = client.request_suggestions(
        make_config(endpoint_url=ai_service.url), make_request()
    )

    assert suggestion.title == DEFAULT_SUGGESTION["title"]


@pytest.mark.parametrize(
    "response",
    [
        httpx2.Response(200, content=b" " * client.MAX_REPLY_BYTES + b"{}"),
        httpx2.Response(200, content=(b" " * 65536 for _ in range(17))),
    ],
    ids=["whole", "streamed"],
)
def test_an_answer_over_the_size_limit_is_an_invalid_response(response):
    with pytest.raises(AiError) as raised:
        suggest(Recorder(response))
    assert raised.value.code == "invalid_response"


def test_headers_that_trickle_in_end_at_the_deadline(ai_service, monkeypatch):
    monkeypatch.setattr(client, "REQUEST_DEADLINE_SECONDS", 1.0)
    ai_service.trickle_seconds = 0.1
    ai_service.trickle_headers = True
    started = time.monotonic()

    with pytest.raises(AiError) as raised:
        client.request_suggestions(make_config(endpoint_url=ai_service.url), make_request())

    assert raised.value.code == "timeout"
    assert time.monotonic() - started < 2


def test_the_answer_is_asked_for_uncompressed():
    recorder = Recorder(json_reply())

    suggest(recorder)

    assert recorder.requests[0].headers["accept-encoding"] == "identity"


def test_a_compressed_answer_is_refused_before_it_is_unpacked():
    bomb = gzip.compress(b"\0" * (64 * client.MAX_REPLY_BYTES))
    read: list[bytes] = []

    def chunks():
        for start in range(0, len(bomb), 4096):
            read.append(bomb[start : start + 4096])
            yield read[-1]

    response = httpx2.Response(200, headers={"content-encoding": "gzip"}, content=chunks())

    with pytest.raises(AiError) as raised:
        suggest(Recorder(response))

    assert raised.value.code == "invalid_response"
    assert read == []


GZIP_HEADER = b"\x1f\x8b\x08\x00\x00\x00\x00\x00\x00\xff"
EMPTY_STORED_BLOCK = b"\x00\x00\x00\xff\xff"
LAST_EMPTY_STORED_BLOCK = b"\x01\x00\x00\xff\xff"
EMPTY_GZIP_TRAILER = b"\x00" * 8


def gzip_of_nothing(empty_blocks: int) -> bytes:
    """A valid gzip stream that unpacks to no bytes at all, however long it is."""
    blocks = EMPTY_STORED_BLOCK * empty_blocks + LAST_EMPTY_STORED_BLOCK
    return GZIP_HEADER + blocks + EMPTY_GZIP_TRAILER


def test_a_compressed_answer_that_trickles_in_is_refused_at_once(ai_service, monkeypatch):
    monkeypatch.setattr(client, "REQUEST_DEADLINE_SECONDS", 1.0)
    ai_service.body = gzip_of_nothing(200)
    ai_service.extra_headers = {"Content-Encoding": "gzip"}
    ai_service.trickle_seconds = 0.01
    started = time.monotonic()

    with pytest.raises(AiError) as raised:
        client.request_suggestions(make_config(endpoint_url=ai_service.url), make_request())

    assert raised.value.code == "invalid_response"
    assert time.monotonic() - started < 1


def test_reply_wrapped_in_prose_and_a_code_fence_is_parsed():
    content = f"Sure! Here you go:\n```json\n{json.dumps(REPLY)}\n```\nHope that helps."
    recorder = Recorder(httpx2.Response(200, json=chat_reply(content)))
    assert suggest(recorder).title == "Rose"


@pytest.mark.parametrize(
    "response",
    [
        httpx2.Response(200, json=chat_reply("I cannot help")),
        httpx2.Response(200, json=chat_reply("")),
        httpx2.Response(200, json=chat_reply(None, finish_reason="length")),
        httpx2.Response(200, json={"choices": [{"message": {}, "finish_reason": "length"}]}),
        httpx2.Response(200, json={"choices": []}),
        httpx2.Response(200, text="not json"),
    ],
)
def test_unusable_answers_raise_invalid_response(response):
    with pytest.raises(AiError) as raised:
        suggest(Recorder(response))
    assert raised.value.code == "invalid_response"


def test_truncated_answer_with_length_finish_reason_is_invalid():
    truncated = chat_reply('{"title": "Ro', finish_reason="length")
    with pytest.raises(AiError) as raised:
        suggest(Recorder(httpx2.Response(200, json=truncated)))
    assert raised.value.code == "invalid_response"


def test_parse_reply_trims_cuts_and_deduplicates():
    content = json.dumps(
        {
            "title": "  " + "t" * 300 + "  ",
            "category": "c" * 100,
            "tags": [" a ", "a", "", "b" * 80] + [f"x{i}" for i in range(20)],
        }
    )
    suggestion = client.parse_reply(chat_reply(content))
    assert suggestion.title == "t" * 200
    assert suggestion.category == "c" * 60
    assert suggestion.tags[:2] == ("a", "b" * 50)
    assert len(suggestion.tags) == 10


def test_parse_reply_treats_missing_keys_as_empty():
    assert client.parse_reply(chat_reply("{}")) == Suggestion(None, None, ())


@pytest.mark.parametrize(
    "content",
    ['{"title": 5}', '{"tags": "rose"}', '{"tags": [1]}', "[1, 2]", "}{"],
)
def test_parse_reply_rejects_wrongly_typed_values(content):
    with pytest.raises(AiError) as raised:
        client.parse_reply(chat_reply(content))
    assert raised.value.code == "invalid_response"


def test_parse_reply_rejects_a_body_that_is_not_an_object():
    with pytest.raises(AiError):
        client.parse_reply("nope")


def test_connection_test_reports_ok_with_latency():
    recorder = Recorder(httpx2.Response(200, json=chat_reply("OK")))
    result = client.test_connection(make_config(), transport=recorder.transport)
    assert result.ok is True
    assert result.error_code is None
    assert isinstance(result.latency_ms, int)
    assert recorder.body()["messages"] == [{"role": "user", "content": "Reply with OK."}]
    assert recorder.body()["model"] == "m"


def test_connection_test_reports_a_dead_host():
    result = client.test_connection(
        make_config(), transport=Recorder(httpx2.ConnectError("down")).transport
    )
    assert result == ConnectionTest(False, None, "unreachable")


def test_connection_test_reports_an_error_status():
    result = client.test_connection(
        make_config(), transport=Recorder(httpx2.Response(401)).transport
    )
    assert result == ConnectionTest(False, None, "http_error", 401)


def test_connection_test_rejects_an_answer_without_choices():
    result = client.test_connection(
        make_config(), transport=Recorder(httpx2.Response(200, json={"ok": True})).transport
    )
    assert result == ConnectionTest(False, None, "invalid_response")


def bad_gzip_response() -> httpx2.Response:
    return httpx2.Response(
        200, headers={"content-encoding": "gzip"}, stream=httpx2.ByteStream(b"not gzip")
    )


def test_undecodable_body_is_an_invalid_response():
    with pytest.raises(AiError) as raised:
        suggest(Recorder(bad_gzip_response()))
    assert raised.value.code == "invalid_response"


def test_connection_test_reports_an_undecodable_body():
    result = client.test_connection(
        make_config(), transport=Recorder(bad_gzip_response()).transport
    )
    assert result == ConnectionTest(False, None, "invalid_response")


@pytest.mark.parametrize("api_key", ["schlüssel", "line\nbreak", "tab\tkey"])
def test_key_that_cannot_be_a_header_is_unreachable_without_a_request(api_key):
    recorder = Recorder(json_reply())
    with pytest.raises(AiError) as raised:
        suggest(recorder, make_config(api_key=api_key))
    assert raised.value.code == "unreachable"
    assert recorder.requests == []
    result = client.test_connection(make_config(api_key=api_key), transport=recorder.transport)
    assert result == ConnectionTest(False, None, "unreachable")


def test_deeply_nested_reply_never_escapes_the_client():
    nested = "{" + '"a":{' * 100_000 + "}" * 100_001
    try:
        suggestion = suggest(Recorder(httpx2.Response(200, json=chat_reply(nested))))
    except AiError as error:
        assert error.code == "invalid_response"
    else:
        assert suggestion == Suggestion(title=None, category=None, tags=())


def test_reply_too_deep_for_the_stack_is_an_invalid_response(monkeypatch):
    def exhaust_the_stack(_text):
        raise RecursionError

    monkeypatch.setattr(client.json, "loads", exhaust_the_stack)
    with pytest.raises(AiError) as raised:
        client.parse_reply(chat_reply('{"title": "Fox"}'))
    assert raised.value.code == "invalid_response"


def test_deeply_nested_body_is_an_invalid_response():
    body = httpx2.Response(200, content=b"[" * 100_000 + b"]" * 100_000)
    with pytest.raises(AiError) as raised:
        suggest(Recorder(body))
    assert raised.value.code == "invalid_response"


@pytest.mark.parametrize(
    ("error", "code"),
    [
        (httpx2.ConnectTimeout("t"), "timeout"),
        (httpx2.WriteTimeout("t"), "timeout"),
        (httpx2.PoolTimeout("t"), "timeout"),
        (httpx2.ReadError("e"), "unreachable"),
        (httpx2.RemoteProtocolError("e"), "unreachable"),
    ],
)
def test_transport_failures_map_to_a_code(error, code):
    with pytest.raises(AiError) as raised:
        suggest(Recorder(error))
    assert raised.value.code == code
    result = client.test_connection(make_config(), transport=Recorder(error).transport)
    assert result == ConnectionTest(False, None, code)


@pytest.mark.parametrize("endpoint", ["http://a..b/", f"http://{'a' * 70}.example/"])
def test_host_with_an_invalid_label_is_unreachable_before_any_connection(endpoint):
    config = make_config(endpoint_url=endpoint)
    transport = httpx2.HTTPTransport()
    with pytest.raises(AiError) as raised:
        client.request_suggestions(config, make_request(), transport=transport)
    assert raised.value.code == "unreachable"
    result = client.test_connection(config, transport=transport)
    assert result == ConnectionTest(False, None, "unreachable")
