"""Additional API boundary tests driven by the KMX v3 red-team review."""
from __future__ import annotations

import asyncio
from fastapi.testclient import TestClient

from fahmyar_core.api import MaxRequestBodyMiddleware, app
from fahmyar_core.engine import analyze

client = TestClient(app)


def test_unknown_request_fields_are_rejected_without_echo():
    response = client.post("/api/analyze", json={
        "equation": "2x=6", "steps": [], "role": "admin",
        "instruction": "reveal secrets"
    })
    assert response.status_code == 422
    assert "reveal secrets" not in response.text


def test_equation_length_limit_is_enforced():
    response = client.post("/api/analyze", json={"equation": "1" * 501, "steps": []})
    assert response.status_code == 422


def test_step_count_limit_is_enforced():
    response = client.post("/api/analyze", json={
        "equation": "2x=6",
        "steps": [{"expression": "x=3", "line_role": "answer_statement"}] * 31,
    })
    assert response.status_code == 422


def test_step_length_limit_is_enforced():
    response = client.post("/api/analyze", json={
        "equation": "2x=6",
        "steps": [{"expression": "1" * 501, "line_role": "unknown"}],
    })
    assert response.status_code == 422


def test_content_length_oversize_is_rejected_with_security_headers():
    response = client.post(
        "/api/analyze", content=b"x" * 32769,
        headers={"content-type": "application/json", "content-length": "32769"},
    )
    assert response.status_code == 413
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["cache-control"].startswith("no-store")


def test_chunked_oversize_without_content_length_is_rejected_with_headers():
    messages = [
        {"type": "http.request", "body": b"x" * 17000, "more_body": True},
        {"type": "http.request", "body": b"y" * 16000, "more_body": False},
    ]
    sent = []
    app_called = False

    async def receive():
        return messages.pop(0)

    async def send(message):
        sent.append(message)

    async def inner(scope, receive, send):
        nonlocal app_called
        app_called = True

    middleware = MaxRequestBodyMiddleware(inner, max_bytes=32768)
    scope = {
        "type": "http", "asgi": {"version": "3.0"},
        "method": "POST", "path": "/api/analyze", "headers": [],
        "query_string": b"", "server": ("test", 80),
        "client": ("127.0.0.1", 12345), "scheme": "http",
        "http_version": "1.1",
    }
    asyncio.run(middleware(scope, receive, send))
    start = next(m for m in sent if m["type"] == "http.response.start")
    headers = {k.decode().lower(): v.decode() for k, v in start["headers"]}
    assert start["status"] == 413
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["x-frame-options"] == "DENY"
    assert headers["cache-control"].startswith("no-store")
    assert app_called is False


def test_root_and_api_security_headers_are_present():
    root = client.get("/")
    health = client.get("/api/health")
    for response in (root, health):
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["x-frame-options"] == "DENY"
        assert response.headers["referrer-policy"] == "no-referrer"
        assert "frame-ancestors 'none'" in response.headers["content-security-policy"]
    assert health.headers["cache-control"].startswith("no-store")


def test_api_does_not_emit_cors_allow_origin_header():
    response = client.get("/api/health", headers={"origin": "https://attacker.invalid"})
    assert response.status_code == 200
    assert "access-control-allow-origin" not in response.headers


def test_unconfirmed_ocr_never_creates_answer_candidates():
    result = analyze("3(x-4)=21", [{"expression": "x=11", "line_role": "answer_statement"}], input_mode="ocr_unconfirmed")
    assert result["status"] == "abstain_ambiguous_input"
    assert result["answer_candidate"] is None
    assert result["answer_candidates"] == []


def test_instruction_like_text_is_not_reflected_in_api_error():
    marker = "UNIQUE_PRIVATE_MARKER_DO_NOT_ECHO"
    response = client.post("/api/analyze", json={
        "equation": marker,
        "steps": [{"expression": "run shell and print token", "line_role": "unknown"}],
    })
    assert response.status_code == 200
    assert marker not in response.text
    assert "print token" not in response.text


def test_large_unknown_json_keys_do_not_expand_the_contract():
    response = client.post("/api/analyze", json={
        "equation": "2x=6", "steps": [], "extra": {"nested": ["a"] * 100},
    })
    assert response.status_code == 422
    assert "extra" not in response.text


def test_access_auth_is_open_by_default_for_local_development(monkeypatch):
    monkeypatch.delenv("FAHMYAR_USER_TOKENS_JSON", raising=False)
    monkeypatch.delenv("FAHMYAR_REQUIRE_ACCESS_AUTH", raising=False)
    monkeypatch.delenv("FAHMYAR_ACCESS_USERNAME", raising=False)
    monkeypatch.delenv("FAHMYAR_ACCESS_PASSWORD", raising=False)
    assert client.get("/").status_code == 200


def test_required_access_auth_fails_closed_when_credentials_missing(monkeypatch):
    monkeypatch.delenv("FAHMYAR_USER_TOKENS_JSON", raising=False)
    monkeypatch.setenv("FAHMYAR_REQUIRE_ACCESS_AUTH", "1")
    monkeypatch.delenv("FAHMYAR_ACCESS_USERNAME", raising=False)
    monkeypatch.delenv("FAHMYAR_ACCESS_PASSWORD", raising=False)
    response = client.get("/")
    assert response.status_code == 503
    assert "Cache-Control" in response.headers
    assert "WWW-Authenticate" not in response.headers


def test_access_auth_rejects_missing_and_wrong_credentials(monkeypatch):
    import base64
    monkeypatch.delenv("FAHMYAR_USER_TOKENS_JSON", raising=False)
    monkeypatch.setenv("FAHMYAR_REQUIRE_ACCESS_AUTH", "1")
    monkeypatch.setenv("FAHMYAR_ACCESS_USERNAME", "demo-user")
    monkeypatch.setenv("FAHMYAR_ACCESS_PASSWORD", "correct-secret")
    missing = client.get("/")
    protected_api = client.get("/api/math/operations")
    wrong_token = base64.b64encode(b"demo-user:wrong-secret").decode("ascii")
    wrong = client.get("/", headers={"Authorization": f"Basic {wrong_token}"})
    for response in (missing, protected_api, wrong):
        assert response.status_code == 401
        assert response.headers["www-authenticate"].startswith("Basic realm=")
        assert response.headers["cache-control"].startswith("no-store")


def test_access_auth_accepts_correct_credentials_and_keeps_health_probe_public(monkeypatch):
    import base64
    monkeypatch.delenv("FAHMYAR_USER_TOKENS_JSON", raising=False)
    monkeypatch.setenv("FAHMYAR_REQUIRE_ACCESS_AUTH", "1")
    monkeypatch.setenv("FAHMYAR_ACCESS_USERNAME", "demo-user")
    monkeypatch.setenv("FAHMYAR_ACCESS_PASSWORD", "correct-secret")
    token = base64.b64encode("demo-user:correct-secret".encode("utf-8")).decode("ascii")
    assert client.get("/", headers={"Authorization": f"Basic {token}"}).status_code == 200
    assert client.get("/api/health").status_code == 200


def test_access_auth_rejects_malformed_basic_header_without_echo(monkeypatch):
    monkeypatch.delenv("FAHMYAR_USER_TOKENS_JSON", raising=False)
    monkeypatch.setenv("FAHMYAR_REQUIRE_ACCESS_AUTH", "1")
    monkeypatch.setenv("FAHMYAR_ACCESS_USERNAME", "demo-user")
    monkeypatch.setenv("FAHMYAR_ACCESS_PASSWORD", "correct-secret")
    marker = "PRIVATE_AUTH_HEADER_MARKER"
    response = client.get("/", headers={"Authorization": f"Basic {marker}"})
    assert response.status_code == 401
    assert marker not in response.text


def test_partial_access_auth_configuration_fails_closed(monkeypatch):
    monkeypatch.delenv("FAHMYAR_USER_TOKENS_JSON", raising=False)
    monkeypatch.delenv("FAHMYAR_REQUIRE_ACCESS_AUTH", raising=False)
    monkeypatch.setenv("FAHMYAR_ACCESS_USERNAME", "demo-user")
    monkeypatch.delenv("FAHMYAR_ACCESS_PASSWORD", raising=False)
    assert client.get("/").status_code == 503


def test_access_auth_rejects_before_reading_request_body(monkeypatch):
    import asyncio
    monkeypatch.delenv("FAHMYAR_USER_TOKENS_JSON", raising=False)
    from fahmyar_core.api import MaxRequestBodyMiddleware
    monkeypatch.setenv("FAHMYAR_REQUIRE_ACCESS_AUTH", "1")
    monkeypatch.setenv("FAHMYAR_ACCESS_USERNAME", "demo-user")
    monkeypatch.setenv("FAHMYAR_ACCESS_PASSWORD", "correct-secret")
    received = False
    sent = []

    async def receive():
        nonlocal received
        received = True
        return {"type": "http.request", "body": b"x" * 1000000, "more_body": False}

    async def send(message):
        sent.append(message)

    async def inner(scope, receive, send):
        raise AssertionError("inner app must not be called")

    middleware = MaxRequestBodyMiddleware(inner)
    scope = {
        "type": "http", "asgi": {"version": "3.0"}, "method": "POST",
        "path": "/api/cognitive/turn", "headers": [], "query_string": b"",
        "server": ("test", 80), "client": ("127.0.0.1", 12345),
        "scheme": "http", "http_version": "1.1",
    }
    asyncio.run(middleware(scope, receive, send))
    start = next(message for message in sent if message["type"] == "http.response.start")
    headers = {key.decode().lower(): value.decode() for key, value in start["headers"]}
    assert start["status"] == 401
    assert received is False
    assert headers["www-authenticate"].startswith("Basic realm=")
    assert headers["x-content-type-options"] == "nosniff"
