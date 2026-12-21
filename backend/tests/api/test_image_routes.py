IMMUTABLE_CACHE = "private, max-age=31536000, immutable"


def cover_urls(client):
    [item] = client.get("/api/patterns").json()["items"]
    return item["cover"]["thumb_url"]


def test_thumb_is_served_as_immutable_webp(client, uploaded):
    uploaded("autumn_leaves")

    response = client.get(cover_urls(client))

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/webp"
    assert response.headers["cache-control"] == IMMUTABLE_CACHE
    assert response.content[:4] == b"RIFF"


def test_full_image_is_served_and_ignores_the_version(client, uploaded):
    uploaded("autumn_leaves")
    image_id = client.get("/api/patterns").json()["items"][0]["cover"]["id"]

    response = client.get(f"/api/images/{image_id}/full?v=99")

    assert response.status_code == 200
    assert response.headers["cache-control"] == IMMUTABLE_CACHE


def test_unknown_image_is_not_found(client):
    response = client.get("/api/images/999/thumb")

    assert response.status_code == 404
    assert response.json() == {"error": {"code": "image_not_found", "params": {}}}
    assert response.headers["cache-control"] == "no-store"


def test_image_without_derivative_file_is_not_found(client, uploaded, paths):
    pattern_id = uploaded("autumn_leaves")
    image_id = client.get("/api/patterns").json()["items"][0]["cover"]["id"]
    paths.image_derivative(pattern_id, image_id, "full").unlink()

    assert client.get(f"/api/images/{image_id}/full").status_code == 404
