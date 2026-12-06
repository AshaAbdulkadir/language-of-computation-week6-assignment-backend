"""Health, OpenAPI, error format, and CORS through the real FastAPI app."""

from datetime import date

from tests.conftest import TEST_ORIGIN, disposable_url, make_client


def assert_error_body(body, code):
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message", "details"}
    assert body["error"]["code"] == code
    assert isinstance(body["error"]["message"], str) and body["error"]["message"]
    assert isinstance(body["error"]["details"], list)


def test_health_ok(test_db_url, init_summary):
    with make_client(test_db_url) as client:
        response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"status", "database", "initialized", "books", "as_of"}
    assert (body["status"], body["database"], body["initialized"], body["books"]) == ("ok", "ok", True, 10000)
    date.fromisoformat(body["as_of"])


def test_health_503_when_database_unreachable(test_db_url):
    # A database that does not exist: every connection attempt fails.
    with make_client(disposable_url("missing")) as client:
        response = client.get("/api/health")
    assert response.status_code == 503
    assert_error_body(response.json(), "database_unavailable")


def test_health_503_when_database_not_initialized(disposable_db):
    with make_client(disposable_db("uninit")) as client:
        response = client.get("/api/health")
    assert response.status_code == 503
    assert_error_body(response.json(), "database_not_initialized")


def test_openapi_and_docs_served(test_db_url):
    with make_client(test_db_url) as client:
        spec = client.get("/openapi.json")
        docs = client.get("/docs")
    assert spec.status_code == 200
    assert "/api/health" in spec.json()["paths"]
    assert "503" in spec.json()["paths"]["/api/health"]["get"]["responses"]
    assert docs.status_code == 200


def test_unknown_route_uses_error_format(test_db_url):
    with make_client(test_db_url) as client:
        response = client.get("/api/does-not-exist")
    assert response.status_code == 404
    assert_error_body(response.json(), "not_found")


def test_cors_allows_the_frontend_origin(test_db_url):
    with make_client(test_db_url) as client:
        response = client.options("/api/health", headers={
            "Origin": TEST_ORIGIN, "Access-Control-Request-Method": "GET"})
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == TEST_ORIGIN


def test_cors_ignores_other_origins(test_db_url):
    with make_client(test_db_url) as client:
        response = client.get("/api/health", headers={"Origin": "http://unknown.example"})
    assert "access-control-allow-origin" not in response.headers
