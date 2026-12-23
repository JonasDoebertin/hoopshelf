import hoopshelf


def test_health_reports_ok_and_version(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": hoopshelf.__version__}


def test_health_answers_head_requests_without_a_body(client):
    response = client.head("/api/health")
    assert response.status_code == 200
    assert response.content == b""
