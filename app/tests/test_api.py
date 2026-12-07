import pytest


def create(client, url="https://example.com/some/long/path"):
    return client.post("/links", json={"url": url})


def test_create_link_returns_code_and_short_url(client):
    response = create(client)

    assert response.status_code == 201
    body = response.get_json()
    assert body["url"] == "https://example.com/some/long/path"
    assert body["short_url"].endswith("/" + body["code"])


@pytest.mark.parametrize(
    "payload",
    [{}, {"url": "not-a-url"}, {"url": "ftp://example.com"}, {"url": 42}, ["https://x.com"]],
)
def test_create_link_rejects_invalid_input(client, payload):
    response = client.post("/links", json=payload)

    assert response.status_code == 400
    assert "message" in response.get_json()


def test_redirect_and_click_counting(client):
    code = create(client).get_json()["code"]

    for _ in range(2):
        response = client.get(f"/{code}")
        assert response.status_code == 302
        assert response.headers["Location"] == "https://example.com/some/long/path"

    stats = client.get(f"/links/{code}/stats").get_json()
    assert stats["clicks"] == 2


def test_unknown_code_returns_json_404(client):
    assert client.get("/doesnotexist").status_code == 404
    response = client.get("/links/doesnotexist/stats")
    assert response.status_code == 404
    assert response.get_json()["error"] == "Not Found"


def test_health_reports_database_state(client, store):
    assert client.get("/health").status_code == 200

    store.healthy = False
    assert client.get("/health").status_code == 503
    # Liveness must not depend on the database.
    assert client.get("/health/live").status_code == 200


def test_error_endpoint_returns_500(client):
    response = client.get("/error")
    assert response.status_code == 500
    assert response.get_json()["error"] == "Internal Server Error"


def test_slow_endpoint(client, monkeypatch):
    monkeypatch.setattr("shortener.routes.time.sleep", lambda seconds: None)
    response = client.get("/slow")
    assert response.status_code == 200
    assert 0.1 <= response.get_json()["delay_seconds"] <= 2.0


def test_metrics_expose_redirect_counter(client):
    code = create(client).get_json()["code"]
    client.get(f"/{code}")

    metrics = client.get("/metrics").get_data(as_text=True)
    assert "url_shortener_redirects_total" in metrics
    assert 'flask_http_request_total{method="GET",status="302"}' in metrics
