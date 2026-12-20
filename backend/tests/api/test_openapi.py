import json

from hoopshelf.api.openapi import render_openapi_json


def test_schema_is_stable_and_lists_health():
    first = render_openapi_json()
    assert first == render_openapi_json()
    assert "/api/health" in json.loads(first)["paths"]
