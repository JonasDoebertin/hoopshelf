import shutil
from contextlib import closing

import pytest
from fastapi.testclient import TestClient

from hoopshelf.db.connection import connect
from hoopshelf.main import create_app
from hoopshelf.paths import Paths
from tests.conftest import config_in, upload_scenario

SEEDED_PATTERNS = {
    "autumn_leaves": ("Seasons", ["leaf", "gift"]),
    "herbst_basics": ("Seasons", ["leaf"]),
    "school_alphabet": ("Fonts", ["baby"]),
    "fox": ("Animals", ["baby", "gift"]),
    "christmas_gnome": ("Christmas", ["gift"]),
}


@pytest.fixture(scope="session")
def library_to_copy(tmp_path_factory):
    """Paths and pattern ids of the seeded library, ingested once because that takes seconds."""
    folder = tmp_path_factory.mktemp("seeded-library")
    config = config_in(folder)
    app = create_app(config, start_worker=False)
    with TestClient(app, headers={"X-Hoopshelf-Request": "1"}) as client:
        pattern_ids = seed(client, folder)
    return Paths(config), pattern_ids


@pytest.fixture
def seeded_library(client, paths, library_to_copy):
    """Five uploaded patterns with categories and tags, as a dict of scenario name to pattern id."""
    source_paths, pattern_ids = library_to_copy
    shutil.copytree(source_paths.library_dir, paths.library_dir, dirs_exist_ok=True)
    shutil.copytree(source_paths.previews_dir, paths.previews_dir, dirs_exist_ok=True)
    with (
        closing(connect(source_paths.db_file)) as source,
        closing(connect(paths.db_file)) as target,
    ):
        source.backup(target)
    return dict(pattern_ids)


def seed(client, folder):
    category_ids = {
        name: client.post("/api/categories", json={"name": name}).json()["id"]
        for name in ("Seasons", "Fonts", "Animals", "Christmas")
    }
    pattern_ids = {}
    for scenario, (category, tags) in SEEDED_PATTERNS.items():
        pattern_id = upload_scenario(client, folder, scenario)
        response = client.patch(
            f"/api/patterns/{pattern_id}",
            json={"category_id": category_ids[category], "tags": tags},
        )
        assert response.status_code == 200, response.json()
        pattern_ids[scenario] = pattern_id
    return pattern_ids
