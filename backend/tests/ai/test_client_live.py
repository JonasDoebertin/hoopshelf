import os
from pathlib import Path

import pytest

from hoopshelf.ai import client
from hoopshelf.ai.client import AiConfig
from tests.ai.test_prompt import make_request

KEY_FILE = os.environ.get("HOOPSHELF_LIVE_AI_KEY_FILE")

pytestmark = pytest.mark.skipif(
    not (KEY_FILE and Path(KEY_FILE).is_file()),
    reason="set HOOPSHELF_LIVE_AI_KEY_FILE to a readable key file to call a real service",
)


@pytest.fixture
def live_config() -> AiConfig:
    return AiConfig(
        endpoint_url=os.environ.get(
            "HOOPSHELF_LIVE_AI_ENDPOINT", "https://inference.hetzner.com/v1/chat/completions"
        ),
        api_key=Path(KEY_FILE).read_text().strip(),
        extra_params={
            "model": os.environ.get("HOOPSHELF_LIVE_AI_MODEL", "zai-org/GLM-5.3-Flash"),
            "reasoning_effort": "low",
            "response_format": {"type": "json_object"},
        },
    )


def test_live_connection(live_config):
    result = client.test_connection(live_config)
    assert result.ok, result.error_code


def test_live_suggestion(live_config):
    request = make_request(images_jpeg=(), other_file_names=(), instruction_text="")
    suggestion = client.request_suggestions(live_config, request)
    assert suggestion.title or suggestion.category or suggestion.tags
