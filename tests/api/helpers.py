"""Assertions shared by the API tests."""


def assert_error(response, status, code):
    """The response has the given status and the standard error body (T24)."""
    assert response.status_code == status, (response.status_code, response.text)
    body = response.json()
    assert set(body) == {"error"}, body
    assert set(body["error"]) == {"code", "message", "details"}, body
    assert body["error"]["code"] == code, body
    assert isinstance(body["error"]["message"], str) and body["error"]["message"], body
    assert isinstance(body["error"]["details"], list), body
    for detail in body["error"]["details"]:
        assert set(detail) == {"location", "field", "message"}, detail
    return body
