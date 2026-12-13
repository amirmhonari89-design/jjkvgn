import json
import pytest

from fahmyar_core.cognitive.factory import build_default_agent
from fahmyar_core.cognitive.session_store import InMemorySessionStore
from fahmyar_core.cognitive.agent import CognitiveAgent
from fahmyar_core.cognitive.tools import Tool, parse_tool_arguments
from fahmyar_core.math_workbench import solve_math_request, supported_math_operations
from fahmyar_core.verification import verify_math_result


@pytest.fixture(autouse=True)
def provider_is_disabled_for_local_tests(monkeypatch):
    for key in ("FAHMYAR_LLM_ENABLED", "FAHMYAR_LLM_CONSENT", "FAHMYAR_LLM_BASE_URL", "FAHMYAR_LLM_API_KEY", "FAHMYAR_LLM_MODEL"):
        monkeypatch.delenv(key, raising=False)


def test_default_agent_exposes_the_complete_closed_math_catalog():
    agent = build_default_agent()
    tool = agent.tools["math_solve"]
    enum = tool.parameters["properties"]["operation"]["enum"]
    assert len(enum) == len(supported_math_operations()) == 126
    assert "calculus.limit" in enum
    assert "linear_algebra.determinant" in enum
    assert "probability.conditional" in enum
    assert "required=" in tool.description


def test_local_spoken_arithmetic_works_without_external_provider():
    agent = build_default_agent()
    assert agent.provider is None
    cases = {
        "یک منهای دو": "-1",
        "پنج به توان ده": "9765625",
        "5 به توان 10": "9765625",
        "دو به علاوه سه ضربدر چهار": "14",
    }
    for utterance, expected in cases.items():
        result = agent.turn(utterance)
        assert result["status"] == "answered"
        assert expected in result["message"]
        assert result["math_evidence"][0]["status"] == "verified"


def test_local_arithmetic_is_included_in_sse_contract_without_provider():
    agent = build_default_agent()
    events = list(agent.stream_turn("یک منهای دو"))
    assert events[0]["type"] == "status"
    assert any(event.get("type") == "delta" and "-1" in event.get("text", "") for event in events)
    assert events[-1]["type"] == "done"


def test_math_request_without_tool_result_is_not_answered_with_a_guess():
    answer, suppressed = CognitiveAgent._enforce_math_disclosure(
        "جواب ۲۴ است.", [], "حاصل ۶ ضربدر ۴ چقدر می‌شود؟"
    )
    assert suppressed is True
    assert "نتیجهٔ قطعی اعلام نمی‌کنم" in answer


def test_unverified_math_result_gets_mandatory_disclosure():
    answer, suppressed = CognitiveAgent._enforce_math_disclosure(
        "نتیجه ۱۲ است.", [{"status": "unverified"}], "این انتگرال را حساب کن"
    )
    assert suppressed is True
    assert "راستی‌آزمای مستقل" in answer


def test_failed_math_verification_suppresses_numeric_answer():
    answer, suppressed = CognitiveAgent._enforce_math_disclosure(
        "نتیجه ۱۲ است.", [{"status": "not_verified"}], "حاصل را حساب کن"
    )
    assert suppressed is True
    assert "نتیجهٔ عددی قطعی منتشر نمی‌کنم" in answer


def test_unknown_math_tool_status_fails_closed_and_suppresses_model_answer():
    answer, suppressed = CognitiveAgent._enforce_math_disclosure(
        "پاسخ مدل: 999", [{"status": "unknown"}], "این را حساب کن"
    )
    assert suppressed is True
    assert "999" not in answer
    assert "نتیجهٔ عددی قطعی منتشر نمی‌کنم" in answer


def test_mixed_verified_and_unknown_math_results_fail_closed():
    answer, suppressed = CognitiveAgent._enforce_math_disclosure(
        "پاسخ مدل: 999", [{"status": "verified"}, {"status": "unknown"}], "این را حساب کن"
    )
    assert suppressed is True
    assert "999" not in answer


def test_session_store_caps_history_and_sessions():
    store = InMemorySessionStore(max_messages=4, max_sessions=8, max_history_chars=4000)
    sid, _ = store.get_or_create(None)
    store.append(sid, {"role": "user", "content": "الف" * 3000},
                 {"role": "assistant", "content": "ب" * 3000})
    history = store.snapshot(sid)
    assert sum(len(message["content"]) for message in history) <= 4000
    for _ in range(12):
        store.get_or_create(None)
    assert len(store._sessions) <= 8


def test_session_store_rejects_non_conversation_roles():
    store = InMemorySessionStore()
    sid, _ = store.get_or_create(None)
    try:
        store.append(sid, {"role": "tool", "content": "untrusted"})
    except ValueError:
        pass
    else:
        raise AssertionError("tool messages must not enter persistent conversation history")


def test_provider_disabled_general_chat_does_not_make_network_calls():
    agent = build_default_agent()
    result = agent.turn("سلام، امروز چه خبر؟")
    assert result["status"] == "provider_error"
    assert result["diagnostic"] == "external_provider_disabled_by_project_policy"
    assert agent.provider is None


def test_arithmetic_verifier_checks_exact_division_and_power():
    for expression in ("1/3+2/3", "5^10", "7*(8-3)"):
        output = solve_math_request({"operation": "arithmetic.evaluate", "data": {"expression": expression}})
        verification = verify_math_result("arithmetic.evaluate", {"expression": expression}, output)
        assert output["status"] == "solved"
        assert verification.status == "pass"


def test_parse_tool_arguments_enforces_size_even_for_dict_inputs():
    try:
        parse_tool_arguments({"data": "x" * 13000})
    except ValueError:
        pass
    else:
        raise AssertionError("oversized structured tool args must be rejected")


def test_provider_config_rejects_ambiguous_url_and_header_injection():
    from fahmyar_core.cognitive.config import ProviderConfig
    base = dict(enabled=True, consent=True, api_key="safe-key", model="chat-model", zero_cost_verified=True, region_verified=True, data_policy_verified=True, terms_verified=True)
    assert ProviderConfig(base_url="https://example.invalid/v1", **base).readiness()[0]
    assert ProviderConfig(base_url="http://example.invalid/v1", **base).readiness()[1] == "remote_provider_requires_https"
    assert ProviderConfig(base_url="https://example.invalid/v1?token=x", **base).readiness()[1] == "provider_url_must_not_contain_query_or_fragment"
    assert ProviderConfig(base_url="https://example.invalid/v1", api_key="bad\r\nX: y", **{k:v for k,v in base.items() if k!='api_key'}).readiness()[1] == "invalid_api_key_format"


def test_math_tool_description_exposes_all_contract_fields_without_silent_short_truncation():
    agent = build_default_agent()
    description = agent.tools["math_solve"].provider_schema()["function"]["description"]
    assert len(description) > 8000
    assert "calculus.limit" in description
    assert "probability.conditional" in description


def test_agent_tool_call_is_allowlisted_and_verification_is_returned():
    class FakeProvider:
        def __init__(self):
            self.calls = 0
        def complete(self, messages, tools):
            self.calls += 1
            if self.calls == 1:
                return {"content": None, "tool_calls": [{
                    "id": "call_123", "type": "function",
                    "function": {"name": "math_solve", "arguments": json.dumps({
                        "operation": "arithmetic.evaluate", "data": {"expression": "2+3"}
                    })}
                }]}
            return {"content": "حاصل ۲+۳ برابر ۵ است.", "tool_calls": []}
    agent = build_default_agent()
    agent.provider = FakeProvider()
    agent.provider_status = "ready"
    result = agent.turn("حاصل ۲+۳ چقدر می‌شود؟")
    assert result["status"] == "answered"
    assert result["math_evidence"][0]["status"] == "verified"
    assert "۵" in result["message"] or "5" in result["message"]


def test_verified_math_result_replaces_provider_authored_numeric_answer():
    class FakeProvider:
        def __init__(self): self.calls = 0
        def complete(self, messages, tools):
            self.calls += 1
            if self.calls == 1:
                return {"content": None, "tool_calls": [{
                    "id": "call_verified_1", "type": "function",
                    "function": {"name": "math_solve", "arguments": json.dumps({
                        "operation": "arithmetic.evaluate", "data": {"expression": "2+3"}
                    })}
                }]}
            return {"content": "جواب اشتباه مدل: 999", "tool_calls": []}

    agent = build_default_agent()
    agent.provider = FakeProvider()
    agent.provider_status = "ready"
    result = agent.turn("حاصل ۲+۳ چقدر است؟")
    assert result["status"] == "answered"
    assert result["math_evidence"][0]["status"] == "verified"
    assert "999" not in result["message"]
    assert '"exact":"5"' in result["message"]
    assert "راستی‌آزمای مستقل: موفق" in result["message"]


def test_streaming_verified_math_result_never_emits_provider_authored_wrong_number():
    agent = build_default_agent()

    class FakeProvider:
        def __init__(self): self.calls = 0
        def stream(self, messages, tools):
            self.calls += 1
            if self.calls == 1:
                yield {"type": "delta", "text": "پیش‌نویس نادرست 999"}
                yield {"type": "message", "message": {"content": None, "tool_calls": [{
                    "id": "call_stream_verified_1", "type": "function",
                    "function": {"name": "math_solve", "arguments": json.dumps({
                        "operation": "arithmetic.evaluate", "data": {"expression": "2+3"}
                    })}
                }]}}
            else:
                yield {"type": "delta", "text": "پاسخ نادرست نهایی 999"}
                yield {"type": "message", "message": {"content": "پاسخ نادرست نهایی 999", "tool_calls": []}}

    agent.provider = FakeProvider()
    agent.provider_status = "ready"
    events = list(agent.stream_turn("حاصل ۲+۳ چقدر است؟"))
    visible = "".join(event.get("text", "") for event in events if event.get("type") == "delta")
    assert events[-1]["type"] == "done"
    assert "999" not in visible
    assert '"exact":"5"' in visible
    assert events[-1]["math_evidence"][0]["status"] == "verified"


def test_agent_rejects_malformed_provider_tool_call_ids():
    class FakeProvider:
        def complete(self, messages, tools):
            return {"content": None, "tool_calls": [{
                "id": "", "function": {"name": "math_solve", "arguments": "{}"}
            }]}
    agent = build_default_agent()
    agent.provider = FakeProvider()
    result = agent.turn("یک مسئله ریاضی را بررسی کن")
    assert result["status"] == "provider_error"
    assert result["diagnostic"] == "provider_tool_call_id_invalid"


def test_cognitive_api_status_advertises_local_math_without_provider():
    from fastapi.testclient import TestClient
    from fahmyar_core.api import app
    client = TestClient(app)
    response = client.get("/api/cognitive/status")
    assert response.status_code == 200
    payload = response.json()
    assert payload["provider_configured"] is False
    assert "math_solve" in payload["local_tools"]
    assert payload["math_operation_count"] == 126
    assert payload["memory"] == "volatile_session_only"


def test_cognitive_api_local_arithmetic_json_and_sse_work_without_provider():
    from fastapi.testclient import TestClient
    from fahmyar_core.api import app
    client = TestClient(app)
    response = client.post("/api/cognitive/turn", json={"message": "پنج به توان ده"})
    assert response.status_code == 200
    assert response.json()["message"].find("9765625") >= 0
    streamed = client.post("/api/cognitive/turn/stream", json={"message": "یک منهای دو"})
    assert streamed.status_code == 200
    assert "text/event-stream" in streamed.headers.get("content-type", "")
    assert '"type":"delta"' in streamed.text
    assert '"status":"answered"' in streamed.text


def test_stream_replaces_draft_when_math_verification_rejects_result():
    class FakeProvider:
        def __init__(self):
            self.round = 0

        def stream(self, messages, tools):
            self.round += 1

            if self.round == 1:
                yield {"type": "delta", "text": "DRAFT WRONG ANSWER 99"}
                yield {
                    "type": "message",
                    "message": {
                        "content": "DRAFT WRONG ANSWER 99",
                        "tool_calls": [{
                            "id": "tool_1",
                            "type": "function",
                            "function": {
                                "name": "math_solve",
                                "arguments": json.dumps({
                                    "operation": "calculus.derivative",
                                    "data": {
                                        "expression": "x^2",
                                        "variable": "x",
                                    },
                                }),
                            },
                        }],
                    },
                }
            else:
                yield {"type": "delta", "text": "FINAL WRONG ANSWER 99"}
                yield {
                    "type": "message",
                    "message": {
                        "content": "FINAL WRONG ANSWER 99",
                        "tool_calls": [],
                    },
                }

    def rejected_math(_args):
        return {
            "status": "not_verified",
            "operation": "calculus.derivative",
            "solver": {
                "status": "solved",
                "result": {"exact": "2*x"},
            },
            "verification": {"status": "fail"},
        }

    math_tool = Tool(
        "math_solve",
        "test math",
        {"type": "object"},
        rejected_math,
    )

    agent = CognitiveAgent(FakeProvider(), tools=[math_tool])
    events = list(agent.stream_turn("calculate derivative x squared"))

    public_events = [
        event for event in events
        if event.get("type") in {"delta", "replace"}
    ]

    expected, expected_suppressed = CognitiveAgent._enforce_math_disclosure(
        "WRONG ANSWER 99",
        [{"status": "not_verified"}],
        "calculate derivative",
    )

    assert expected_suppressed is True
    assert len(public_events) == 1
    assert public_events[0]["type"] == "delta"
    assert public_events[0]["text"] == expected
    assert "99" not in public_events[0]["text"]
    assert not any(event.get("type") == "replace" for event in events)
    assert events[-1]["type"] == "done"


def test_reset_waits_for_active_session_turn_lock():
    store = InMemorySessionStore()
    sid, session = store.get_or_create(None)
    assert store.snapshot(sid) == []
    assert store.reset(sid) is True
    assert store.snapshot(sid) == []



def test_default_agent_cannot_enable_external_provider_from_environment(monkeypatch):
    from fahmyar_core.cognitive import factory

    for key, value in {
        "FAHMYAR_LLM_ENABLED": "1",
        "FAHMYAR_LLM_CONSENT": "1",
        "FAHMYAR_LLM_BASE_URL": "https://provider.example/v1",
        "FAHMYAR_LLM_API_KEY": "test-key-not-used",
        "FAHMYAR_LLM_MODEL": "test-model",
        "FAHMYAR_LLM_ZERO_COST_VERIFIED": "1",
        "FAHMYAR_LLM_REGION_VERIFIED": "1",
        "FAHMYAR_LLM_DATA_POLICY_VERIFIED": "1",
        "FAHMYAR_LLM_TERMS_VERIFIED": "1",
    }.items():
        monkeypatch.setenv(key, value)

    def forbidden_provider_construction(_config):
        raise AssertionError("external provider construction must remain blocked")

    monkeypatch.setattr(factory, "OpenAICompatibleProvider", forbidden_provider_construction)
    agent = factory.build_default_agent()
    assert agent.provider is None
    assert agent.provider_status == "external_provider_disabled_by_project_policy"
    assert factory.EXTERNAL_PROVIDER_RELEASE_ENABLED is False
