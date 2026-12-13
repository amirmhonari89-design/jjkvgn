from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient  # noqa: E402

from fahmyar_core import __version__  # noqa: E402
from fahmyar_core.api import app  # noqa: E402

OUT = ROOT / "reports" / "API_SMOKE_v0.8.3-alpha.json"
client = TestClient(app)
checks: list[dict[str, Any]] = []


def record(name: str, ok: bool, response=None, detail: dict[str, Any] | None = None, expected_status: int | None = None):
    payload = response.content if response is not None else b""
    checks.append({
        "check": name,
        "status": "PASS" if ok else "FAIL",
        "http_status": response.status_code if response is not None else None,
        "response_sha256": hashlib.sha256(payload).hexdigest() if response is not None else None,
        "detail": detail or {},
        **({"expected_http_status": expected_status} if expected_status is not None else {}),
    })


health = client.get("/api/health")
h = health.json()
record("GET /api/health", health.status_code == 200 and h.get("product_version") == __version__ and h.get("math_operation_count") == 126,
       health, {"product_version": h.get("product_version"), "math_operations": h.get("math_operation_count")})

caps = client.get("/api/math/capabilities")
c = caps.json()
record("GET /api/math/capabilities", caps.status_code == 200 and c.get("operation_count") == 126 and c.get("universal_math_claim") is False,
       caps, {"operation_count": c.get("operation_count"), "phase_counts": c.get("phase_counts")})

ops = client.get("/api/math/operations")
o = ops.json()
record("GET /api/math/operations", ops.status_code == 200 and o.get("count") == 126 and len(o.get("operations", [])) == 126,
       ops, {"count": o.get("count")})

pre = client.get("/api/ops/preflight")
p = pre.json()
dep = p.get("dependency_security", {})
observed = dep.get("observed_versions", {})
minimums = dep.get("minimum_versions", {})

def version_tuple(value: str | None):
    import re
    match = re.match(r"^(\d+)\.(\d+)\.(\d+)", value or "")
    return tuple(int(part) for part in match.groups()) if match else None

expected_dependency_status = "PASS"
for distribution, minimum in minimums.items():
    current_tuple = version_tuple(observed.get(distribution))
    minimum_tuple = version_tuple(minimum)
    if current_tuple is None or minimum_tuple is None or current_tuple < minimum_tuple:
        expected_dependency_status = "FAIL"
        break
expected_overall_status = "FAIL" if expected_dependency_status == "FAIL" else "PARTIAL"
record(
    "GET /api/ops/preflight reflects installed dependency floors",
    pre.status_code == 200
    and dep.get("status") == expected_dependency_status
    and p.get("overall_status") == expected_overall_status,
    pre,
    {
        "overall_status": p.get("overall_status"),
        "dependency_security_status": dep.get("status"),
        "expected_dependency_status": expected_dependency_status,
        "observed_versions": observed,
        "minimum_versions": minimums,
    },
)

missing = client.post("/api/math/plan", json={"operation": "calculus.derivative", "data": {}})
m = missing.json()
record("POST /api/math/plan missing fields fails closed", missing.status_code == 200 and m.get("status") == "invalid_input" and m.get("input_contract", {}).get("status") == "FAIL",
       missing, {"planner_status": m.get("status"), "code": m.get("code")})

planned = client.post("/api/math/plan", json={"operation": "calculus.derivative", "data": {"expression": "x^2", "variable": "x"}})
pl = planned.json()
record("POST /api/math/plan field-set only", planned.status_code == 200 and pl.get("status") == "planned" and pl.get("execution_performed") is False and pl.get("solver_plan", {}).get("execution_status") == "NOT_RUN",
       planned, {"planner_status": pl.get("status"), "solver_execution": pl.get("solver_plan", {}).get("execution_status")})

solved = client.post("/api/math/solve", json={"operation": "arithmetic.evaluate", "data": {"expression": "2+3"}})
s = solved.json()
record("POST /api/math/solve arithmetic smoke", solved.status_code == 200 and s.get("status") == "solved",
       solved, {"solve_status": s.get("status")})

skills = client.get("/api/learning/skills")
sk = skills.json()
record("GET /api/learning/skills", skills.status_code == 200 and len(sk.get("skills", [])) == 5,
       skills, {"skills": len(sk.get("skills", []))})

home = client.get("/")
record("GET /", home.status_code == 200 and "فهم" in home.text,
       home, {"bytes": len(home.content)})

js = client.get("/static/app.js")
record("GET /static/app.js", js.status_code == 200 and len(js.content) > 1000,
       js, {"bytes": len(js.content)})

css = client.get("/static/style.css")
record("GET /static/style.css", css.status_code == 200 and len(css.content) > 1000,
       css, {"bytes": len(css.content)})

input_import = client.get("/static/input_import.js")
record("GET /static/input_import.js", input_import.status_code == 200 and b"parseNumericCsvColumn" in input_import.content,
       input_import, {"bytes": len(input_import.content)})

docs = client.get("/docs")
record("GET /docs disabled", docs.status_code == 404, docs, {"expected": "404"})

openapi = client.get("/openapi.json")
record("GET /openapi.json disabled", openapi.status_code == 404, openapi, {"expected": "404"})

chat_caps = client.get("/api/chat/capabilities")
cc = chat_caps.json()
record("GET /api/chat/capabilities provider-free", chat_caps.status_code == 200 and cc.get("provider") == "none" and cc.get("persistence") == "disabled" and cc.get("confirmation_required") is True,
       chat_caps, {"provider":cc.get("provider"), "persistence":cc.get("persistence")})

chat_proposal = client.post("/api/chat/propose", json={"text":"معادله ۲x+۱=۹ را حل کن"})
cp = chat_proposal.json()
record("POST /api/chat/propose no-execution", chat_proposal.status_code == 200 and cp.get("status") == "proposal_ready" and cp.get("execution_performed") is False,
       chat_proposal, {"status":cp.get("status"), "requires_confirmation":cp.get("requires_confirmation")})

chat_execute_payload = {key:cp[key] for key in ("proposal_id", "operation", "data", "ir")}
chat_execute_payload["confirmed"] = True
chat_execution = client.post("/api/chat/execute", json=chat_execute_payload)
ce = chat_execution.json()
record("POST /api/chat/execute verified equation", chat_execution.status_code == 200 and ce.get("pipeline_status") == "verified" and ce.get("verification",{}).get("status") == "pass" and ce.get("answer",{}).get("solutions") == ["4"],
       chat_execution, {"pipeline_status":ce.get("pipeline_status"), "verification":ce.get("verification",{}).get("status")})

provider = client.get("/api/ai/provider-status")
pr = provider.json()
record("GET /api/ai/provider-status disabled", provider.status_code == 200 and pr.get("status") == "disabled" and pr.get("network_calls_enabled") is False,
       provider, {"status":pr.get("status"), "network_calls_enabled":pr.get("network_calls_enabled")})

api_routes = [route for route in app.routes if getattr(route, "path", "").startswith("/api/")]
param_details = []
for route in api_routes:
    dependant = getattr(route, "dependant", None)
    param_details.append({
        "path": route.path,
        "query_parameter_count": len(getattr(dependant, "query_params", [])),
        "header_parameter_count": len(getattr(dependant, "header_params", [])),
        "form_parameter_count": sum(
            1 for field in getattr(dependant, "body_params", [])
            if getattr(getattr(field, "field_info", None), "media_type", "application/json") != "application/json"
        ),
    })
param_total = sum(x["query_parameter_count"] + x["header_parameter_count"] + x["form_parameter_count"] for x in param_details)
checks.append({
    "check": "API parameter surface inspection",
    "status": "PASS" if param_total == 0 and len(api_routes) == 16 else "FAIL",
    "http_status": None,
    "response_sha256": None,
    "detail": {"route_count": len(api_routes), "query_header_form_declarations": param_total},
})

result = {
    "report_id": "FAHMYAR-API-SMOKE-0.8.3-alpha",
    "product_version": __version__,
    "operation_count": c.get("operation_count"),
    "operation_contract_count": len(json.loads((ROOT / "fahmyar_core/assets/schemas/operation_contracts_v1.json").read_text(encoding="utf-8"))["operations"]),
    "check_count": len(checks),
    "pass_count": sum(x["status"] == "PASS" for x in checks),
    "fail_count": sum(x["status"] == "FAIL" for x in checks),
    "checks": checks,
    "api_parameter_surface": param_details,
    "observed_versions": {
        name: __import__("importlib.metadata", fromlist=["version"]).version(name)
        for name in ("fastapi", "pydantic", "sympy", "starlette")
    },
    "interpretation": "Local TestClient smoke only. Not patched-dependency compatibility, Cloud edge, internet-facing penetration test, or deployment proof.",
}
OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps({k: result[k] for k in ("report_id", "check_count", "pass_count", "fail_count", "observed_versions")}, ensure_ascii=False, indent=2))
if result["fail_count"]:
    raise SystemExit(1)
