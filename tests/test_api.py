import asyncio
import json
from pathlib import Path

from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator

from fahmyar_core.api import app

client = TestClient(app)
SCHEMA = json.loads((Path(__file__).resolve().parents[1] / "schemas" / "runtime_output_v1.json").read_text(encoding="utf-8"))


def _simple_ir_v2_payload(confirmed=False):
    return {
        "operation": "school.solve_equation",
        "ir": {
            "schema_version": "2.0",
            "intent": "solve_equation",
            "variables": [{"id": "v_x", "symbol": "x", "domain": "real", "unit": None}],
            "quantities": [],
            "entities": [],
            "relations": [],
            "unknowns": ["v_x"],
            "constraints": [{
                "id": "c1", "kind": "equation", "expression": "2*x+1=9",
                "variable_refs": ["v_x"], "source_span": None,
            }],
            "assumptions": [],
            "source_spans": [],
            "ambiguity_flags": [],
            "raw_text_present": False,
        },
        "field_bindings": {
            "equation": {"ref": "c1"},
            "variable": {"ref": "v_x"},
        },
        "constants": {"domain": "real"},
        "source_lengths": {},
        "confirmed": confirmed,
    }


def test_chat_api_proposes_two_unknown_ir_v2_system():
    prompt = "سن علی ۳ سال بیشتر از رضا است و مجموع سن آن ها ۲۱ سال است."
    response = client.post("/api/chat/propose", json={"text": prompt})
    assert response.status_code == 200
    output = response.json()
    assert output["status"] == "proposal_ready"
    assert output["operation"] == "school.solve_system"
    assert output["ir"]["schema_version"] == "2.0"
    assert output["plan"]["status"] == "planned"
    assert prompt not in response.text
    assert output["execution_performed"] is False


def test_chat_api_executes_v2_only_after_confirmation_and_verifier_pass():
    prompt = "سن علی ۳ سال بیشتر از رضا است و مجموع سن آن ها ۲۱ سال است."
    proposal = client.post("/api/chat/propose", json={"text": prompt}).json()
    payload = {
        key: proposal[key]
        for key in ("proposal_id", "operation", "ir", "field_bindings", "constants", "source_lengths")
    }
    payload["confirmed"] = False
    rejected = client.post("/api/chat/execute-ir-v2", json=payload)
    assert rejected.status_code == 422

    payload["confirmed"] = True
    response = client.post("/api/chat/execute-ir-v2", json=payload)
    assert response.status_code == 200, response.text
    output = response.json()
    assert output["pipeline_status"] == "verified"
    assert output["answer"]["solution_count"] == 1
    assert output["answer"]["solutions"][0] == {"a": "12", "b": "9"}
    assert output["persistence"] == "disabled"
    assert output["execution_performed"] is True


def test_persian_interpret_v2_api_returns_multi_unknown_ir_without_raw_prompt():
    prompt = "سن علی ۳ سال بیشتر از رضا است و مجموع سن آن ها ۲۱ سال است."
    response = client.post("/api/math/interpret-fa-v2", json={"text": prompt})
    assert response.status_code == 200
    output = response.json()
    assert output["status"] == "candidate_ready"
    assert output["problem_structure"]["unknown_count"] == 2
    assert len(output["ir"]["constraints"]) == 2
    assert output["ir"]["raw_text_present"] is False
    assert prompt not in response.text
    assert output["execution_performed"] is False
    assert output["persistence"] == "disabled"


def _simple_percentage_sqrt_dag():
    return {
        "ir": {
            "schema_version": "2.0",
            "intent": "verified_multi_operation_calculation",
            "variables": [],
            "quantities": [
                {"id": "q_percent", "value": "25", "unit": None, "dimension": [], "source_span": None},
                {"id": "q_total", "value": "80", "unit": None, "dimension": [], "source_span": None},
            ],
            "entities": [], "relations": [], "unknowns": [], "constraints": [],
            "assumptions": [], "source_spans": [], "ambiguity_flags": [],
            "raw_text_present": False,
        },
        "nodes": [
            {
                "id": "percent",
                "operation": "percentage.of",
                "field_bindings": {
                    "percent": {"ref": "q_percent"},
                    "value": {"ref": "q_total"},
                },
                "constants": {},
                "depends_on": [],
            },
            {
                "id": "root",
                "operation": "arithmetic.sqrt",
                "field_bindings": {
                    "value": {"node_output": {"node_id": "percent", "path": ["exact"]}},
                },
                "constants": {},
                "depends_on": ["percent"],
            },
        ],
        "source_lengths": {},
        "request_id": "12345678-aaaa",
        "confirmed": False,
        "plan_fingerprint": None,
    }


def test_dag_plan_api_previews_order_and_edges_without_running_solver():
    payload = _simple_percentage_sqrt_dag()
    response = client.post("/api/math/plan-dag", json=payload)
    assert response.status_code == 200, response.text
    plan = response.json()
    assert plan["status"] == "planned"
    assert plan["execution_order"] == ["percent", "root"]
    assert any(edge["kind"] == "verified_data" for edge in plan["edges"])
    assert plan["execution_performed"] is False
    assert plan["persistence"] == "disabled"
    payload["plan_fingerprint"] = plan["plan_fingerprint"]
    payload["confirmed"] = True
    solved = client.post("/api/math/solve-dag", json=payload)
    assert solved.status_code == 200, solved.text
    output = solved.json()
    assert output["status"] == "completed"
    assert [step["status"] for step in output["trace"]] == ["verified", "verified"]
    assert output["final_answer"]["exact"] == "√(20)"
    assert output["persistence"] == "disabled"


def test_dag_cancel_api_is_principal_scoped_and_unknown_request_is_safe():
    response = client.post("/api/math/cancel-dag", json={"request_id": "abcdef12-0000"})
    assert response.status_code == 200
    assert response.json()["status"] == "not_active"
    assert response.json()["cancellation_requested"] is False


def test_ir_v2_plan_endpoint_adapts_semantics_without_execution():
    response = client.post("/api/math/plan-ir-v2", json=_simple_ir_v2_payload())
    assert response.status_code == 200
    output = response.json()
    assert output["status"] == "planned"
    assert output["input_contract"] == "typed_math_ir_v2"
    assert output["adapter_status"] == "ADAPTED"
    assert output["execution_performed"] is False
    assert output["persistence"] == "disabled"


def test_ir_v2_solve_requires_explicit_confirmation():
    response = client.post("/api/math/solve-ir-v2", json=_simple_ir_v2_payload())
    assert response.status_code == 400
    assert "تأیید" in response.json()["detail"]


def test_ir_v2_solve_runs_through_isolated_verified_pipeline():
    response = client.post("/api/math/solve-ir-v2", json=_simple_ir_v2_payload(confirmed=True))
    assert response.status_code == 200, response.text
    output = response.json()
    assert output["status"] == "executed"
    assert output["input_contract"] == "typed_math_ir_v2"
    assert output["execution_performed"] is True
    assert output["persistence"] == "disabled"
    assert output["solver_output"]["answer_policy"]["pipeline_status"] == "verified"
    assert output["solver_output"]["answer"]["solutions"] == ["4"]


def test_ir_v2_api_requires_source_length_metadata_for_source_spans():
    payload = _simple_ir_v2_payload()
    payload["ir"]["source_spans"] = [{"source_id": "request", "start": 0, "end": 99}]
    no_lengths = client.post("/api/math/plan-ir-v2", json=payload)
    assert no_lengths.status_code == 422
    payload["source_lengths"] = {"request": 10}
    out_of_bounds = client.post("/api/math/plan-ir-v2", json=payload)
    assert out_of_bounds.status_code == 422


def test_ir_v2_api_rejects_raw_text_and_extra_properties():
    payload = _simple_ir_v2_payload()
    payload["ir"]["raw_text_present"] = True
    response = client.post("/api/math/plan-ir-v2", json=payload)
    assert response.status_code == 422
    payload = _simple_ir_v2_payload()
    payload["ir"]["raw_prompt"] = "نباید پذیرفته شود"
    response = client.post("/api/math/plan-ir-v2", json=payload)
    assert response.status_code == 422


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
