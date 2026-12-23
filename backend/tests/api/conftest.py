import pytest

SEEDED_PATTERNS = {
    "autumn_leaves": ("Seasons", ["leaf", "gift"]),
    "herbst_basics": ("Seasons", ["leaf"]),
    "school_alphabet": ("Fonts", ["baby"]),
    "fox": ("Animals", ["baby", "gift"]),
    "christmas_gnome": ("Christmas", ["gift"]),
}


@pytest.fixture
def seeded_library(client, uploaded):
    """Five uploaded patterns with categories and tags, as a dict of scenario name to pattern id."""
    category_ids = {
        name: client.post("/api/categories", json={"name": name}).json()["id"]
        for name in ("Seasons", "Fonts", "Animals", "Christmas")
    }
    pattern_ids = {}
    for scenario, (category, tags) in SEEDED_PATTERNS.items():
        pattern_id = uploaded(scenario)
        response = client.patch(
            f"/api/patterns/{pattern_id}",
            json={"category_id": category_ids[category], "tags": tags},
        )
        assert response.status_code == 200, response.json()
        pattern_ids[scenario] = pattern_id
    return pattern_ids
