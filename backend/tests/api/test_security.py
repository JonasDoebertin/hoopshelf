import pytest

HEADER = {"X-Hoopshelf-Request": "1"}


def test_post_without_the_header_is_forbidden(bare_client):
    response = bare_client.post("/api/health")
    assert response.status_code == 403
    assert response.json() == {"error": {"code": "missing_request_header", "params": {}}}


def test_post_with_the_header_reaches_the_router(bare_client):
    assert bare_client.post("/api/health", headers=HEADER).status_code == 405


def test_header_with_another_value_is_forbidden(bare_client):
    response = bare_client.post("/api/health", headers={"X-Hoopshelf-Request": "0"})
    assert response.status_code == 403


@pytest.mark.parametrize("method", ["PUT", "PATCH", "DELETE"])
def test_every_state_changing_method_needs_the_header(bare_client, method):
    assert bare_client.request(method, "/api/health").status_code == 403


def test_unknown_api_post_without_the_header_is_forbidden(bare_client):
    assert bare_client.post("/api/nope").status_code == 403


def test_unknown_api_post_with_the_header_is_a_json_404(bare_client):
    response = bare_client.post("/api/nope", headers=HEADER)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


@pytest.mark.parametrize("method", ["GET", "HEAD", "OPTIONS"])
def test_safe_methods_need_no_header(bare_client, method):
    assert bare_client.request(method, "/api/health").status_code != 403


def test_every_response_carries_the_security_headers(bare_client):
    for response in (bare_client.get("/api/health"), bare_client.post("/api/health")):
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["referrer-policy"] == "same-origin"
        assert response.headers["x-frame-options"] == "SAMEORIGIN"
