from __future__ import annotations

from fastapi.testclient import TestClient

from fahmyar_core.api import app

client = TestClient(app)


def test_persian_two_unknown_problem_becomes_redacted_planner_system_preview():
    source = "مجموع دو عدد ۱۱ است و عدد اول ۳ واحد بیشتر از عدد دوم است."
    response = client.post("/api/math/interpret-fa-plan", json={"text": source})

    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "planned"
    assert result["typed_ir_v2_validation"] == "PASS"
    assert result["planner_preview"]["status"] == "planned"
    node = result["planner_preview"]["nodes"][0]
    assert node["operation"] == "school.solve_system"
    assert node["input_validation_status"] == "PASS"
    assert result["requires_confirmation"] is True
    assert result["execution_performed"] is False
    assert result["persistence"] == "disabled"
    assert result["provider"] == "none"
    assert result["source_text_returned"] is False
    assert source not in response.text


def test_persian_ambiguous_difference_abstains_without_planner_call(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("planner must not run for clarification-required text")

    monkeypatch.setattr(
        "fahmyar_core.multi_operation_planner.plan_multi_operation_request",
        forbidden,
    )
    response = client.post(
        "/api/math/interpret-fa-plan",
        json={"text": "مجموع دو عدد ۱۱ و اختلافشان ۳ است."},
    )

    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "clarification_required"
    assert result["execution_performed"] is False
    assert result["persistence"] == "disabled"
    assert "مجموع دو عدد ۱۱ و اختلافشان ۳ است." not in response.text


def test_persian_out_of_grammar_text_is_not_interpreted_or_echoed():
    source = "این متن هیچ الگوی پشتیبانی‌شده‌ای ندارد."
    response = client.post("/api/math/interpret-fa-plan", json={"text": source})

    assert response.status_code == 200
    assert response.json()["status"] == "not_interpreted"
    assert source not in response.text
    assert response.json()["execution_performed"] is False


def test_persian_planner_rejects_oversized_input_at_api_boundary():
    response = client.post("/api/math/interpret-fa-plan", json={"text": "الف" * 501})

    assert response.status_code == 422
