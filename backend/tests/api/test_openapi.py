import json

from fastapi import APIRouter
from pydantic import BaseModel

from hoopshelf import main
from hoopshelf.api.openapi import render_openapi_json
from hoopshelf.main import create_app


class Payload(BaseModel):
    name: str


def test_schema_is_stable_and_lists_health():
    first = render_openapi_json()
    assert first == render_openapi_json()
    assert "/api/health" in json.loads(first)["paths"]


def test_error_responses_use_the_error_shape(config, monkeypatch):
    router = APIRouter(prefix="/api/_test")

    @router.post("/validated")
    def validated(payload: Payload) -> None:
        return None

    monkeypatch.setattr(main, "API_ROUTERS", [*main.API_ROUTERS, router])
    schema = create_app(config).openapi()

    error_ref = {"$ref": "#/components/schemas/ErrorOut"}
    responses = schema["paths"]["/api/_test/validated"]["post"]["responses"]
    for status in ("422", "4XX", "5XX"):
        assert responses[status]["content"]["application/json"]["schema"] == error_ref
    assert "HTTPValidationError" not in schema["components"]["schemas"]
    error_body = schema["components"]["schemas"]["ErrorBody"]
    assert set(error_body["required"]) == {"code", "params"}


def test_every_real_route_declares_client_errors(config):
    schema = create_app(config).openapi()

    for path_item in schema["paths"].values():
        for operation in path_item.values():
            assert "4XX" in operation["responses"]
