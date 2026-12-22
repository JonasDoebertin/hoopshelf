import time
from contextlib import closing

import pytest
from fastapi.testclient import TestClient

from hoopshelf.config import Config
from hoopshelf.db.connection import connect, transaction
from hoopshelf.main import create_app
from tests.builders.library import seed_pattern, seed_patterns

pytestmark = pytest.mark.slow

LIBRARY_SIZE = 500
LARGE_PATTERN_DESIGNS = 60
ANSWER_LIMIT_SECONDS = 0.3
TIMED_RUNS = 5


@pytest.fixture(scope="module")
def library(tmp_path_factory):
    """A client for a library of 500 patterns, and the id of one more pattern with 60 designs."""
    root = tmp_path_factory.mktemp("speed")
    (root / "data").mkdir()
    (root / "library").mkdir()
    config = Config(
        data_dir=root / "data",
        library_dir=root / "library",
        frontend_dir=None,
        password=None,
        max_upload_bytes=512 * 1024 * 1024,
    )
    with TestClient(create_app(config, start_worker=False)) as client:
        with closing(connect(config.data_dir / "hoopshelf.db")) as conn, transaction(conn):
            seed_patterns(conn, LIBRARY_SIZE)
            large_pattern_id = seed_pattern(conn, LIBRARY_SIZE, design_count=LARGE_PATTERN_DESIGNS)
        yield client, large_pattern_id


def fastest_answer(client: TestClient, url: str) -> float:
    """The fastest of a few answers, so one hiccup of a shared runner does not fail the test."""
    durations = []
    for _ in range(TIMED_RUNS):
        started = time.perf_counter()
        response = client.get(url)
        durations.append(time.perf_counter() - started)
        assert response.status_code == 200, response.json()
    fastest = min(durations)
    print(f"{url}: {fastest * 1000:.1f} ms")
    return fastest


@pytest.mark.parametrize("query", ["limit=60", "limit=60&q=leaf"])
def test_a_page_of_a_large_library_answers_quickly(library, query):
    client, _ = library
    body = client.get(f"/api/patterns?{query}").json()
    assert len(body["items"]) == 60
    assert body["total"] > 60

    assert fastest_answer(client, f"/api/patterns?{query}") < ANSWER_LIMIT_SECONDS


def test_the_detail_of_a_pattern_with_60_designs_answers_quickly(library):
    client, pattern_id = library
    detail = client.get(f"/api/patterns/{pattern_id}").json()
    assert len(detail["designs"]) == LARGE_PATTERN_DESIGNS
    assert detail["duplicate_matches"]

    assert fastest_answer(client, f"/api/patterns/{pattern_id}") < ANSWER_LIMIT_SECONDS
