import asyncio
import json
from pathlib import Path

from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator

from fahmyar_core.api import app

client = TestClient(app)
SCHEMA = json.loads((Path(__file__).resolve().parents[1] / "schemas" / "runtime_output_v1.json").read_text(encoding="utf-8"))


def test_health_is_server_only_and_ephemeral():
    response = client.get("/api/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["runtime_mode"] == "server_only"
    assert payload["persistence"] == "disabled"


def test_analyze_endpoint_returns_normative_schema_only():
    response = client.post("/api/analyze", json={
        "equation": "3(x-4)=21",
        "steps": [
            {"expression": "3x-12=21", "line_role": "equation"},
            {"expression": "3x=33", "line_role": "equation"},
            {"expression": "x=11", "line_role": "answer_statement"},
        ],
    })
    assert response.status_code == 200
    output = response.json()
    assert output["status"] == "correct"
    assert output["answer_candidate"]["value"] == "11"
    assert not any(key.startswith("expected_") for key in output)
    Draft202012Validator(SCHEMA).validate(output)


def test_endpoint_abstains_on_unconfirmed_ocr_without_candidates():
    response = client.post("/api/analyze", json={
        "equation": "2x+3=7",
        "input_mode": "ocr_unconfirmed",
        "steps": [{"expression": "x=2", "line_role": "answer_statement"}],
    })
    assert response.status_code == 200
    output = response.json()
    assert output["abstain_reason"] == "ocr_unconfirmed_input"
    assert output["answer_candidate"] is None
    assert output["answer_candidates"] == []


def test_step_limits_are_enforced():
    response = client.post("/api/analyze", json={
        "equation": "x=1",
        "steps": [{"expression": "x=1", "line_role": "answer_statement"}] * 31,
    })
    assert response.status_code == 422


def test_blank_equation_returns_structured_missing_context():
    response = client.post("/api/analyze", json={"equation": "   ", "steps": []})
    assert response.status_code == 200
    assert response.json()["status"] == "abstain_missing_context"


def test_missing_source_context_returns_structured_abstention():
    response = client.post("/api/analyze", json={"equation": None, "steps": [
        {"expression": "x=4", "line_role": "answer_statement"}
    ]})
    assert response.status_code == 200
    output = response.json()
    assert output["status"] == "abstain_missing_context"
    assert output["answer_candidate"]["value"] == "4"
    assert output["answer_check"] == "not_verifiable"


def test_ocr_confirmed_is_accepted_but_ocr_unconfirmed_is_not_interpreted():
    confirmed = client.post("/api/analyze", json={"equation": "2x=4", "input_mode": "ocr_confirmed",
        "steps": [{"expression": "x=2", "line_role": "answer_statement"}]})
    unconfirmed = client.post("/api/analyze", json={"equation": "2x=4", "input_mode": "ocr_unconfirmed",
        "steps": [{"expression": "x=2", "line_role": "answer_statement"}]})
    assert confirmed.status_code == 200 and confirmed.json()["status"] == "correct"
    assert unconfirmed.status_code == 200 and unconfirmed.json()["answer_candidates"] == []


def test_ui_static_assets_and_security_headers_are_served():
    page = client.get("/")
    script = client.get("/static/app.js")
    stylesheet = client.get("/static/style.css")
    assert page.status_code == 200 and 'src="/static/app.js"' in page.text
    assert script.status_code == 200 and "line_answer_bearing" not in script.text
    assert stylesheet.status_code == 200
    assert page.headers["content-security-policy"].find("script-src 'self'") >= 0
    assert page.headers["x-frame-options"] == "DENY"
    assert page.headers["x-content-type-options"] == "nosniff"
    assert page.headers["referrer-policy"] == "no-referrer"


def test_cognitive_experience_and_locally_hosted_scene_assets_are_served():
    page = client.get("/cognitive")
    assert page.status_code == 200
    assert 'lang="fa" dir="rtl"' in page.text
    assert 'src="/static/cognitive/app.js"' in page.text
    assert 'src="/static/cognitive/audio.js"' in page.text
    assert 'src="/static/cognitive/scene.js"' in page.text
    assert "https://" not in page.text

    for asset in ("experience.css", "audio.js", "scene.js", "scene-engine.min.js", "multimodal.js"):
        response = client.get(f"/static/cognitive/{asset}")
        assert response.status_code == 200

    status = client.get("/api/cognitive/status")
    assert status.status_code == 200
    assert status.json()["persistent_storage"] is False


def test_api_responses_are_not_cacheable():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store, max-age=0"


def test_unknown_request_fields_are_rejected():
    response = client.post("/api/analyze", json={
        "equation": "x=1",
        "steps": [{"expression": "x=1", "line_role": "answer_statement", "expected_status": "correct"}],
    })
    assert response.status_code == 422


def test_oversized_content_length_is_rejected_with_security_headers():
    response = client.post("/api/analyze", content=b"{}", headers={
        "content-type": "application/json",
        "content-length": "32769",
    })
    assert response.status_code == 413
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["cache-control"] == "no-store, max-age=0"


def test_blank_step_is_returned_as_closed_structured_abstention():
    response = client.post("/api/analyze", json={
        "equation": "x=1",
        "steps": [{"expression": "", "line_role": "equation"}],
    })
    assert response.status_code == 200
    output = response.json()
    assert output["status"] == "abstain_parse_failure"
    assert output["abstain_reason"] == "malformed_syntax"
    assert output["abstain_step"] == 1
    assert output["answer_candidate"] is None


def test_browser_client_has_no_unsafe_html_or_persistent_storage_sinks():
    script = (Path(__file__).resolve().parents[1] / "web" / "app.js").read_text(encoding="utf-8")
    forbidden = (
        "innerHTML", "outerHTML", "insertAdjacentHTML", "document.write(",
        "eval(", "new Function", "localStorage", "sessionStorage",
    )
    for sink in forbidden:
        assert sink not in script


def test_body_limit_rejects_chunked_request_without_content_length():
    # Exercise the actual ASGI app with no Content-Length header, as a chunked
    # transfer would arrive. TestClient always supplies a length for byte bodies.
    sent = []
    chunks = [b"a" * 20000, b"b" * 12769]
    request_messages = [
        {"type": "http.request", "body": chunk, "more_body": index < len(chunks) - 1}
        for index, chunk in enumerate(chunks)
    ]

    async def receive():
        if request_messages:
            return request_messages.pop(0)
        return {"type": "http.disconnect"}

    async def send(message):
        sent.append(message)

    scope = {
        "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
        "method": "POST", "scheme": "http", "path": "/api/analyze",
        "raw_path": b"/api/analyze", "query_string": b"", "root_path": "",
        "headers": [(b"content-type", b"application/json")],
        "server": ("testserver", 80), "client": ("testclient", 12345),
    }
    asyncio.run(app(scope, receive, send))

    start = next(item for item in sent if item["type"] == "http.response.start")
    body = b"".join(item.get("body", b"") for item in sent if item["type"] == "http.response.body")
    headers = {key.lower(): value for key, value in start["headers"]}
    assert start["status"] == 413
    assert "اندازه".encode("utf-8") in body
    assert headers[b"x-frame-options"] == b"DENY"
    assert headers[b"cache-control"] == b"no-store, max-age=0"



def test_wheel_runtime_assets_match_development_sources():
    root = Path(__file__).resolve().parents[1]
    package_assets = root / "fahmyar_core" / "assets"
    assert (root / "schemas" / "runtime_output_v1.json").read_bytes() == (
        package_assets / "schemas" / "runtime_output_v1.json"
    ).read_bytes()
    for name in ("index.html", "app.js", "style.css"):
        assert (root / "web" / name).read_bytes() == (package_assets / "web" / name).read_bytes()
