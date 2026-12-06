"""T20, T22, T24, and OpenAPI accuracy."""

import time

from tests.api.helpers import assert_error
from tests.conftest import TEST_ORIGIN, clone_database, disposable_url, drop_database, make_client


# ---------------------------------------------------------------- T24: one error format

def test_error_format_for_every_kind_of_error(ro_api):
    assert_error(ro_api.get("/api/nothing-here"), 404, "not_found")
    assert_error(ro_api.get("/api/books/999999"), 404, "not_found")
    assert_error(ro_api.delete("/api/dashboard"), 405, "method_not_allowed")
    assert_error(ro_api.get("/api/books?page=0"), 422, "validation_error")
    body = assert_error(ro_api.post("/api/members", content=b"{not json", headers={"Content-Type": "application/json"}),
                        422, "validation_error")
    assert body["error"]["details"]


def test_unexpected_errors_return_500_without_internals(ro_db_url, seed_date):
    client = make_client(ro_db_url, today=seed_date, raise_server_exceptions=False)

    def boom():
        raise RuntimeError("secret internal detail")

    client.app.add_api_route("/api/test-boom", boom)
    with client:
        r = client.get("/api/test-boom")
    body = assert_error(r, 500, "internal_error")
    assert "secret" not in r.text and body["error"]["message"] == "An unexpected error occurred."


# ---------------------------------------------------------------- T22: database unavailable and recovery

def test_database_unavailable_then_recovers(template_db_url, seed_date):
    url = disposable_url("recovery")
    drop_database(url)                                  # make sure it does not exist yet
    try:
        with make_client(url, today=seed_date) as client:
            for path in ("/api/health", "/api/books", "/api/dashboard", "/api/loans"):
                assert_error(client.get(path), 503, "database_unavailable")
            assert_error(client.post("/api/members", json={"first_name": "A", "last_name": "B",
                                                            "email": "a@example.edu"}), 503, "database_unavailable")
            clone_database(template_db_url, url)        # the database comes back
            deadline = time.monotonic() + 90
            while client.get("/api/health").status_code != 200:
                assert time.monotonic() < deadline, "the API did not recover within 90 seconds"
                time.sleep(1)
            recovery_seconds = 90 - (deadline - time.monotonic())
            print("recovered after {:.1f} s".format(recovery_seconds))
            assert client.get("/api/books").json()["total"] == 10000
    finally:
        drop_database(url)


# ---------------------------------------------------------------- T20: CORS

def test_cors_preflight_for_a_write_from_the_frontend(ro_api):
    r = ro_api.options("/api/loans", headers={"Origin": TEST_ORIGIN, "Access-Control-Request-Method": "POST",
                                              "Access-Control-Request-Headers": "content-type"})
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == TEST_ORIGIN
    assert "POST" in r.headers["access-control-allow-methods"]
    assert "content-type" in r.headers["access-control-allow-headers"].lower()


def test_cors_rejects_other_origins(ro_api):
    preflight = ro_api.options("/api/loans", headers={"Origin": "http://evil.example",
                                                      "Access-Control-Request-Method": "POST"})
    assert preflight.status_code == 400 and "access-control-allow-origin" not in preflight.headers
    simple = ro_api.get("/api/books?page_size=1", headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in simple.headers
    allowed = ro_api.get("/api/books?page_size=1", headers={"Origin": TEST_ORIGIN})
    assert allowed.headers["access-control-allow-origin"] == TEST_ORIGIN


# ---------------------------------------------------------------- OpenAPI accuracy

EXPECTED_OPERATIONS = {
    ("/api/health", "get"), ("/api/dashboard", "get"), ("/api/ingestion/runs", "get"),
    ("/api/books", "get"), ("/api/books", "post"),
    ("/api/books/{book_id}", "get"), ("/api/books/{book_id}", "patch"), ("/api/books/{book_id}", "delete"),
    ("/api/members", "get"), ("/api/members", "post"),
    ("/api/members/{member_id}", "get"), ("/api/members/{member_id}", "patch"), ("/api/members/{member_id}", "delete"),
    ("/api/loans", "get"), ("/api/loans", "post"), ("/api/loans/{loan_id}", "get"), ("/api/loans/{loan_id}/return", "post"),
}


def test_openapi_describes_every_endpoint_and_error(ro_api):
    spec = ro_api.get("/openapi.json").json()
    operations = {(path, method) for path, item in spec["paths"].items() for method in item}
    assert operations == EXPECTED_OPERATIONS
    schemas = spec["components"]["schemas"]
    assert "HTTPValidationError" not in schemas          # every 422 documents the real error format
    for path, method in EXPECTED_OPERATIONS:
        responses = spec["paths"][path][method]["responses"]
        for code, response in responses.items():
            if code.startswith(("4", "5")):
                assert response["content"]["application/json"]["schema"]["$ref"].endswith("/ErrorResponse"), (path, method, code)
        if path != "/api/health":
            assert "503" in responses, (path, method)


def test_openapi_request_schemas_match_the_rules(ro_api):
    schemas = ro_api.get("/openapi.json").json()["components"]["schemas"]
    loan_create = schemas["LoanCreate"]
    assert set(loan_create["properties"]) == {"book_id", "member_id"}     # no client dates (B8)
    assert loan_create["additionalProperties"] is False
    assert set(schemas["BookCreate"]["required"]) == {"title", "authors"}
    assert set(schemas["MemberCreate"]["required"]) == {"first_name", "last_name", "email"}
    assert set(schemas["LoanCounts"]["properties"]) == {"all", "active", "on_loan", "due_soon", "overdue", "returned"}
    params = {p["name"] for p in ro_api.get("/openapi.json").json()["paths"]["/api/books"]["get"]["parameters"]}
    assert params == {"q", "year", "available", "sort", "order", "page", "page_size"}
