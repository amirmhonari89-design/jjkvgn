import base64
import json

import pytest

from fahmyar_core.cognitive.multimodal import (
    MAX_IMAGE_BYTES, image_data_url, validate_image_attachment,
    validate_text_attachment,
)
from fahmyar_core.cognitive.config import ProviderConfig
from fahmyar_core.cognitive.provider import OpenAICompatibleProvider
from fahmyar_core.cognitive.factory import build_default_agent


def _tiny_png_b64():
    # Valid 1x1 PNG byte sequence; content signature and MIME are sufficient for
    # this input-boundary test (no image decoder is invoked on the server).
    data = bytes.fromhex(
        "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
        "0000000b49444154789c636000020000050001a5f645400000000049454e44ae426082"
    )
    return base64.b64encode(data).decode("ascii")


def test_image_attachment_validates_bytes_and_builds_data_url():
    item = {"filename":"diagram.png", "mime_type":"image/png", "data_base64":_tiny_png_b64()}
    validated = validate_image_attachment(item)
    assert validated["filename"] == "diagram.png"
    assert validated["mime_type"] == "image/png"
    assert image_data_url(item).startswith("data:image/png;base64,")


def test_image_attachment_rejects_mime_spoofing_and_bad_base64():
    item = {"filename":"fake.jpg", "mime_type":"image/jpeg", "data_base64":_tiny_png_b64()}
    with pytest.raises(ValueError, match="image_content_type_mismatch"):
        validate_image_attachment(item)
    item["data_base64"] = "%%%not-base64%%%"
    with pytest.raises(ValueError, match="invalid_image_base64"):
        validate_image_attachment(item)


def test_text_attachment_rejects_unsupported_extensions_and_binary_content():
    with pytest.raises(ValueError, match="unsupported_text_file_type"):
        validate_text_attachment({"filename":"payload.exe", "text":"hello"})
    with pytest.raises(ValueError, match="binary_text_file_rejected"):
        validate_text_attachment({"filename":"payload.txt", "text":"a\x00b"})


def test_text_attachment_sanitizes_windows_path():
    value = validate_text_attachment({"filename":r"C:\\Users\\A\\notes.md", "text":"safe"})
    assert value["filename"] == "notes.md"


def test_vision_is_opt_in_even_for_deepseek_flash():
    import os
    from unittest.mock import patch
    env = {
        "FAHMYAR_LLM_ENABLED": "1",
        "FAHMYAR_LLM_CONSENT": "1",
        "FAHMYAR_LLM_BASE_URL": "https://example.invalid/v1",
        "FAHMYAR_LLM_API_KEY": "test-key",
        "FAHMYAR_LLM_MODEL": "free/deepseek-v4.1-flash",
    }
    with patch.dict(os.environ, env, clear=True):
        config = ProviderConfig.from_env()
    assert config.thinking_enabled is True
    assert config.vision_enabled is False


def test_deepseek_config_accepts_explicit_thinking_and_vision_settings():
    config = ProviderConfig(
        enabled=True, consent=True, base_url="https://gateway.example.invalid/v1",
        api_key="test-key", model="free/deepseek-v4.1-flash", vision_enabled=True,
        zero_cost_verified=True, region_verified=True, data_policy_verified=True, terms_verified=True,
    )
    assert config.readiness() == (True, "ready")
    assert config.thinking_enabled is True
    assert config.vision_enabled is True


def test_deepseek_payload_contains_thinking_and_multimodal_messages():
    config = ProviderConfig(
        enabled=True, consent=True, base_url="https://gateway.example.invalid/v1",
        api_key="test-key", model="free/deepseek-v4.1-flash",
        thinking_enabled=True, reasoning_effort="high", vision_enabled=True,
        zero_cost_verified=True, region_verified=True, data_policy_verified=True, terms_verified=True,
    )
    provider = OpenAICompatibleProvider(config)
    message = {"role":"user", "content":[
        {"type":"text", "text":"این شکل چیست؟"},
        {"type":"image_url", "image_url":{"url":"data:image/png;base64,AAAA", "detail":"auto"}},
    ]}
    payload = provider._payload([message], [])
    assert payload["thinking"] == {"type":"enabled"}
    assert payload["reasoning_effort"] == "high"
    assert payload["messages"][0]["content"][1]["type"] == "image_url"
    assert "temperature" not in payload


def test_provider_stream_keeps_reasoning_private_and_assembles_tool_call_deltas():
    from unittest.mock import patch

    config = ProviderConfig(
        enabled=True, consent=True, base_url="https://gateway.example.invalid/v1",
        api_key="test-key", model="free/deepseek-v4.1-flash",
        zero_cost_verified=True, region_verified=True,
        data_policy_verified=True, terms_verified=True,
    )
    provider = OpenAICompatibleProvider(config)

    class FakeResponse:
        status = 200
        headers = {"Content-Type": "text/event-stream"}
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def __iter__(self):
            chunks = [
                {"choices":[{"delta":{"reasoning_content":"private-reasoning-marker"}}]},
                {"choices":[{"delta":{"content":"پاسخ مقدماتی"}}]},
                {"choices":[{"delta":{"tool_calls":[{"index":0,"id":"call_1","type":"function","function":{"name":"math_solve","arguments":"{\"operation\":"}}]}}]},
                {"choices":[{"delta":{"tool_calls":[{"index":0,"function":{"arguments":"\"arithmetic.evaluate\",\"data\":{\"expression\":\"2+3\"}}"}}]}}]},
            ]
            for chunk in chunks:
                yield ("data: " + json.dumps(chunk, ensure_ascii=False) + "\n").encode("utf-8")
            yield b"data: [DONE]\n"

    with patch("fahmyar_core.cognitive.provider.urlopen", return_value=FakeResponse()):
        events = list(provider.stream([{"role":"user","content":"حاصل ۲+۳؟"}], []))
    visible = [event["text"] for event in events if event.get("type") == "delta"]
    assert visible == ["پاسخ مقدماتی"]
    final = events[-1]["message"]
    assert "reasoning_content" not in final
    assert "private-reasoning-marker" not in json.dumps(final, ensure_ascii=False)
    assert final["tool_calls"][0]["id"] == "call_1"
    arguments = json.loads(final["tool_calls"][0]["function"]["arguments"])
    assert arguments == {"operation":"arithmetic.evaluate", "data":{"expression":"2+3"}}
    assert "private-reasoning-marker" not in "".join(visible)


def test_tool_call_turn_never_persists_or_forwards_provider_reasoning_content():
    agent = build_default_agent()

    class FakeProvider:
        def __init__(self):
            self.calls = 0
            self.seen_reasoning = False
        def complete(self, messages, tools):
            self.calls += 1
            if self.calls == 1:
                return {
                    "role":"assistant", "content":None,
                    "reasoning_content":"private internal reasoning marker",
                    "tool_calls":[{
                        "id":"call_math_1", "type":"function",
                        "function":{"name":"math_solve", "arguments":json.dumps({
                            "operation":"arithmetic.evaluate", "data":{"expression":"2+3"}
                        })},
                    }],
                }
            previous = next(m for m in messages if m.get("role") == "assistant" and m.get("tool_calls"))
            self.seen_reasoning = "reasoning_content" in previous
            return {"role":"assistant", "content":"حاصل برابر ۵ است.", "reasoning_content":"private internal reasoning marker", "tool_calls":[]}

    fake = FakeProvider()
    agent.provider = fake
    agent.provider_status = "ready"
    result = agent.turn("حاصل ۲+۳ چقدر است؟")
    assert result["status"] == "answered"
    assert fake.seen_reasoning is False
    stored = json.dumps(agent.store.snapshot(result["session_id"]), ensure_ascii=False)
    assert "private internal reasoning marker" not in stored
    assert "reasoning_content" not in stored
    assert "private internal reasoning marker" not in result["message"]


def test_session_store_strips_provider_internal_reasoning_fields():
    from fahmyar_core.cognitive.session_store import InMemorySessionStore
    store = InMemorySessionStore()
    sid, _ = store.get_or_create(None)
    store.append(sid, {"role":"assistant", "content":"safe answer", "reasoning_content":"secret marker"})
    stored = store.snapshot(sid)
    assert stored == [{"role":"assistant", "content":"safe answer"}]


def test_streaming_agent_never_persists_provider_reasoning_content():
    agent = build_default_agent()

    class FakeProvider:
        def stream(self, messages, tools):
            yield {"type":"delta", "text":"پاسخ قابل نمایش"}
            yield {"type":"message", "message":{
                "role":"assistant", "content":"پاسخ قابل نمایش",
                "reasoning_content":"stream private reasoning marker", "tool_calls":[]}}

    agent.provider = FakeProvider()
    agent.provider_status = "ready"
    events = list(agent.stream_turn("یک توضیح عمومی بده"))
    done = events[-1]
    assert done["type"] == "done"
    stored = json.dumps(agent.store.snapshot(done["session_id"]), ensure_ascii=False)
    assert "stream private reasoning marker" not in stored
    assert "reasoning_content" not in stored
    assert all("stream private reasoning marker" not in json.dumps(event, ensure_ascii=False) for event in events)


def test_image_and_text_attachments_are_sent_current_turn_only():
    agent = build_default_agent()

    class FakeProvider:
        def __init__(self): self.last_messages = None
        def complete(self, messages, tools):
            self.last_messages = messages
            return {"role":"assistant", "content":"تصویر و فایل دریافت شدند.", "tool_calls":[]}

    fake = FakeProvider()
    agent.provider = fake
    agent.provider_status = "ready"
    images = [{"filename":"diagram.png", "mime_type":"image/png", "data_base64":_tiny_png_b64()}]
    text_files = [{"filename":"notes.txt", "text":"متن آزمایشی"}]
    result = agent.turn("این ورودی‌ها را بررسی کن", images=images, text_files=text_files)
    assert result["status"] == "answered"
    current = fake.last_messages[-1]["content"]
    assert isinstance(current, list)
    assert any(part.get("type") == "image_url" for part in current)
    assert "متن آزمایشی" in current[0]["text"]
    snapshot = json.dumps(agent.store.snapshot(result["session_id"]), ensure_ascii=False)
    assert "data:image/png" not in snapshot
    assert _tiny_png_b64() not in snapshot
    assert "notes.txt" in snapshot
    assert "محتوای آزمایشی" not in snapshot



def test_provider_config_reads_all_four_policy_gates_from_environment():
    import os
    from unittest.mock import patch
    env = {
        "FAHMYAR_LLM_ENABLED": "1",
        "FAHMYAR_LLM_CONSENT": "1",
        "FAHMYAR_LLM_BASE_URL": "https://example.invalid/v1",
        "FAHMYAR_LLM_API_KEY": "test-key",
        "FAHMYAR_LLM_MODEL": "free/deepseek-v4.1-flash",
        "FAHMYAR_LLM_ZERO_COST_VERIFIED": "1",
        "FAHMYAR_LLM_REGION_VERIFIED": "1",
        "FAHMYAR_LLM_DATA_POLICY_VERIFIED": "1",
        "FAHMYAR_LLM_TERMS_VERIFIED": "1",
    }
    with patch.dict(os.environ, env, clear=True):
        config = ProviderConfig.from_env()
    assert config.zero_cost_verified is True
    assert config.region_verified is True
    assert config.data_policy_verified is True
    assert config.terms_verified is True
    assert config.readiness() == (True, "ready")


def test_provider_is_blocked_until_all_external_policy_checks_are_verified():
    config = ProviderConfig(
        enabled=True, consent=True, base_url="https://gateway.example.invalid/v1",
        api_key="test-key", model="free/deepseek-v4.1-flash",
    )
    assert config.readiness() == (False, "zero_mandatory_cost_not_verified")
    config = ProviderConfig(
        enabled=True, consent=True, base_url="https://gateway.example.invalid/v1",
        api_key="test-key", model="free/deepseek-v4.1-flash",
        zero_cost_verified=True, region_verified=True,
        data_policy_verified=True, terms_verified=True,
    )
    assert config.readiness() == (True, "ready")


def test_turn_request_accepts_bounded_image_and_text_attachments():
    from fahmyar_core.cognitive.api import TurnRequest
    payload = TurnRequest(
        message="این تصویر و فایل را بررسی کن",
        images=[{"filename":"diagram.png", "mime_type":"image/png", "data_base64":_tiny_png_b64()}],
        text_files=[{"filename":"notes.txt", "text":"متن مجاز"}],
        external_consent=True,
    )
    assert len(payload.images) == 1
    assert payload.text_files[0].filename == "notes.txt"


def test_turn_request_rejects_unsupported_or_oversized_attachments():
    from pydantic import ValidationError
    from fahmyar_core.cognitive.api import TurnRequest
    with pytest.raises(ValidationError):
        TurnRequest(message="بررسی", images=[{"filename":"x.svg", "mime_type":"image/svg+xml", "data_base64":_tiny_png_b64()}])
    with pytest.raises(ValidationError):
        TurnRequest(message="بررسی", text_files=[{"filename":"tool.exe", "text":"x"}])


def test_multimodal_body_limit_is_scoped_only_to_cognitive_turn_routes():
    from fahmyar_core.api import request_body_limit
    assert request_body_limit("/api/cognitive/turn") == 12 * 1024 * 1024
    assert request_body_limit("/api/cognitive/turn/stream") == 12 * 1024 * 1024
    assert request_body_limit("/api/math/solve") == 32768
    assert request_body_limit("/api/analyze") == 32768

def test_wheel_package_data_includes_nested_cognitive_assets():
    from pathlib import Path
    project_root = Path(__file__).resolve().parents[1]
    pyproject = (project_root / "pyproject.toml").read_text(encoding="utf-8")
    assert '"assets/web/cognitive/*.html"' in pyproject
    assert '"assets/web/cognitive/*.js"' in pyproject
    assert '"assets/web/cognitive/*.css"' in pyproject
    assert '"assets/web/cognitive/vendor/*.js"' in pyproject
    assert '"assets/web/cognitive/vendor/*.txt"' in pyproject


def test_existing_math_tool_stays_available_without_provider():
    agent = build_default_agent()
    result = agent.turn("یک منهای دو")
    assert result["status"] == "answered"
    assert "-1" in result["message"]


def test_external_consent_disclosure_matches_reasoning_retention_behavior():
    from pathlib import Path
    source = (Path(__file__).resolve().parents[1] / "fahmyar_core" / "assets" / "web" / "cognitive" / "multimodal.js").read_text(encoding="utf-8")
    assert "reasoning داخلیِ دریافتی از ارائه‌دهنده در تاریخچهٔ فهم‌یار ذخیره یا در درخواست بعدی بازفرستاده نمی‌شود" in source
    assert "مدت نگهداری داده در سمت ارائه‌دهنده تابع سیاست همان سرویس است" in source
    assert "reasoning_content داخلیِ ذخیره‌شده در RAM نیز ممکن است" not in source
