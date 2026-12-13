from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from fahmyar_core.api import app
from fahmyar_core.learning import (
    LearningInputError,
    _challenge,
    check_answer,
    generate_practice,
    get_hint,
    list_skills,
)

client = TestClient(app)


def test_learning_catalog_is_small_explicit_and_stateless():
    payload = list_skills()
    assert payload["status"] == "ready"
    assert payload["persistence"] == "disabled"
    assert payload["synthetic_only"] is True
    assert len(payload["skills"]) == 5
    assert len({row["skill_id"] for row in payload["skills"]}) == 5


@pytest.mark.parametrize("skill_id", [
    "linear_equation", "fraction_addition", "percentage_of",
    "arithmetic_sequence", "quadratic_roots",
])
def test_challenges_are_reproducible_answer_is_not_exposed_and_correct_answer_checks(skill_id):
    first = generate_practice(skill_id, seed=20261209, count=5)
    second = generate_practice(skill_id, seed=20261209, count=5)
    assert first == second
    assert len(first["items"]) == 5
    encoded = json.dumps(first, ensure_ascii=False)
    assert '"expected"' not in encoded
    assert '"solution_steps"' not in encoded

    for item in first["items"]:
        challenge = _challenge(skill_id, 20261209, item["index"])
        if challenge["answer_kind"] == "fraction":
            from fahmyar_core.math_workbench import fraction_text
            answer = fraction_text(challenge["expected"])
        else:
            from fahmyar_core.math_workbench import fraction_text
            answer = ",".join(fraction_text(value) for value in challenge["expected"])
        checked = check_answer(item["challenge_id"], answer)
        assert checked["status"] == "correct"
        assert checked["correct"] is True
        assert checked["solution_revealed"] is True


def test_exact_fraction_answer_accepts_persian_digits():
    challenge = _challenge("fraction_addition", 123456, 0)
    from fahmyar_core.math_workbench import fraction_text
    expected = fraction_text(challenge["expected"])
    translated = expected.translate(str.maketrans("0123456789-.", "۰۱۲۳۴۵۶۷۸۹−٫"))
    assert check_answer(challenge["challenge_id"], translated)["correct"] is True


def test_incorrect_answer_does_not_reveal_solution():
    item = generate_practice("linear_equation", 7)["items"][0]
    result = check_answer(item["challenge_id"], "999999")
    assert result["status"] == "incorrect"
    assert result["solution_revealed"] is False
    assert "answer" not in result
    assert "solution_steps_fa" not in result


def test_hints_are_revealed_one_at_a_time_and_bounded():
    item = generate_practice("linear_equation", 77)["items"][0]
    first = get_hint(item["challenge_id"], 0)
    assert first["status"] == "hint" and first["hint_index"] == 0
    assert first["has_more"] is True
    last = get_hint(item["challenge_id"], item["hint_count"] - 1)
    assert last["has_more"] is False
    with pytest.raises(LearningInputError):
        get_hint(item["challenge_id"], item["hint_count"])


def test_challenge_id_tampering_or_unknown_skill_is_rejected():
    with pytest.raises(LearningInputError):
        check_answer("unknown:1:0", "1")
    with pytest.raises(LearningInputError):
        check_answer("linear_equation:4294967296:0", "1")


def test_learning_api_generates_checks_and_hints_without_persistence():
    skills = client.get("/api/learning/skills")
    assert skills.status_code == 200
    assert skills.json()["persistence"] == "disabled"

    created = client.post("/api/learning/practice", json={
        "skill_id": "linear_equation", "seed": 1234, "count": 1,
    })
    assert created.status_code == 200
    item = created.json()["items"][0]
    assert "expected" not in item
    assert "answer" not in item

    hint = client.post("/api/learning/hint", json={
        "challenge_id": item["challenge_id"], "hint_index": 0,
    })
    assert hint.status_code == 200 and hint.json()["hint"]

    challenge = _challenge("linear_equation", 1234, 0)
    from fahmyar_core.math_workbench import fraction_text
    correct = client.post("/api/learning/check", json={
        "challenge_id": item["challenge_id"],
        "answer": fraction_text(challenge["expected"]),
    })
    assert correct.status_code == 200
    assert correct.json()["status"] == "correct"
    assert correct.json()["solution_revealed"] is True


def test_learning_api_rejects_extra_fields_without_reflection():
    secret = "DO_NOT_REFLECT_THIS"
    response = client.post("/api/learning/practice", json={
        "skill_id": "linear_equation", "seed": 1, "unexpected": secret,
    })
    assert response.status_code == 422
    assert secret not in response.text


def test_operational_preflight_never_claims_cloud_or_blind_gate_pass():
    response = client.get("/api/ops/preflight")
    assert response.status_code == 200
    data = response.json()
    assert data["overall_status"] in {"FAIL", "PARTIAL"}
    assert data["preflight_id"] == "FAHMYAR-OPS-PREFLIGHT-v2"
    dependency_status = data["dependency_security"]["status"]
    assert dependency_status == data["local_checks"]["security_dependency_minimums"]
    assert data["dependency_security"]["vulnerability_database_audit"] == "NOT_RUN"
    assert data["external_checks"]["cloud_provider_and_region"] == "NOT_RUN"
    assert data["external_checks"]["independent_blind_evaluation"] == "NOT_RUN"
    assert data["external_checks"]["official_festival_track_rules"] == "UNKNOWN"


def test_every_normal_response_has_ephemeral_request_id_and_no_store_for_api():
    response = client.get("/api/health")
    assert response.status_code == 200
    request_id = response.headers.get("x-request-id")
    assert request_id and len(request_id) == 32
    assert response.headers["cache-control"] == "no-store, max-age=0"


def test_frontend_learning_controls_use_text_nodes_and_no_storage_sinks():
    root = Path(__file__).resolve().parents[1]
    html = (root / "web" / "index.html").read_text(encoding="utf-8")
    js = (root / "web" / "app.js").read_text(encoding="utf-8")
    for identifier in (
        "learningSkill", "generatePractice", "learningQuestion", "learningAnswer",
        "checkLearning", "nextLearningHint", "learningFeedback", "learningSolution",
    ):
        assert f'id="{identifier}"' in html
    assert "textContent" in js
    for unsafe in ("innerHTML", "outerHTML", "eval(", "new Function", "localStorage", "sessionStorage"):
        assert unsafe not in js


def test_learning_answer_bounds_and_count_bounds_are_enforced():
    assert client.post("/api/learning/practice", json={
        "skill_id": "linear_equation", "seed": 1, "count": 6,
    }).status_code == 422
    assert client.post("/api/learning/check", json={
        "challenge_id": "linear_equation:1:0", "answer": "x" * 121,
    }).status_code == 422


def test_openapi_schema_endpoint_is_disabled():
    assert client.get("/openapi.json").status_code == 404
    assert client.get("/docs").status_code == 404
    assert client.get("/redoc").status_code == 404
