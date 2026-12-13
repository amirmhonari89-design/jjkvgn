from __future__ import annotations

import base64
import hashlib
import json

import pytest
from fastapi.testclient import TestClient

from fahmyar_core.api import app
from fahmyar_core.cognitive.agent import CognitiveAgent
from fahmyar_core.cognitive.session_store import InMemorySessionStore


def _basic(username: str, token: str) -> dict[str, str]:
    raw = f"{username}:{token}".encode("utf-8")
    return {"Authorization": "Basic " + base64.b64encode(raw).decode("ascii")}


def test_store_rejects_cross_principal_reuse_without_disclosing_owner():
    store = InMemorySessionStore()
    sid, session = store.get_or_create(None, owner_id="student_a", active_turn=True)
    try:
        with pytest.raises(ValueError):
            store.get_or_create(sid, owner_id="student_b", active_turn=True)
        assert store.snapshot(sid, owner_id="student_b") == []
        with pytest.raises(KeyError):
            store.append(sid, {"role": "user", "content": "private"}, owner_id="student_b")
        assert store.snapshot(sid, owner_id="student_a") == []
    finally:
        store.end_turn(sid, session)


def test_reset_requires_session_owner_and_does_not_delete_other_users_session():
    store = InMemorySessionStore()
    sid, session = store.get_or_create(None, owner_id="student_a")
    assert store.reset(sid, owner_id="student_b") is False
    assert store.snapshot(sid, owner_id="student_a") == []
    assert store.reset(sid, owner_id="student_a") is True


def test_agent_owner_is_applied_to_turn_and_reset():
    store = InMemorySessionStore()
    agent = CognitiveAgent(provider=None, store=store)
    first = agent.turn("hello", owner_id="student_a")
    assert first["status"] == "provider_error"
    sid = first["session_id"]
    second = agent.turn("hello", session_id=sid, owner_id="student_b")
    assert second["status"] == "invalid_input"
    assert agent.reset(sid, owner_id="student_b") is False
    assert agent.reset(sid, owner_id="student_a") is True


def test_user_token_map_authenticates_distinct_principals_and_blocks_session_cross_access(monkeypatch):
    token_a = "A" * 43
    token_b = "B" * 43
    token_map = {
        "student_a": hashlib.sha256(token_a.encode()).hexdigest(),
        "student_b": hashlib.sha256(token_b.encode()).hexdigest(),
    }
    monkeypatch.setenv("FAHMYAR_REQUIRE_ACCESS_AUTH", "1")
    monkeypatch.setenv("FAHMYAR_USER_TOKENS_JSON", json.dumps(token_map))
    monkeypatch.delenv("FAHMYAR_ACCESS_USERNAME", raising=False)
    monkeypatch.delenv("FAHMYAR_ACCESS_PASSWORD", raising=False)
    client = TestClient(app)

    created = client.post("/api/cognitive/turn", json={"message": "یک منهای دو"}, headers=_basic("student_a", token_a))
    assert created.status_code == 200
    sid = created.json()["session_id"]

    denied = client.post("/api/cognitive/turn", json={"message": "یک منهای دو", "session_id": sid}, headers=_basic("student_b", token_b))
    assert denied.status_code == 422
    assert "session_owner_mismatch" not in denied.text

    wrong_reset = client.post("/api/cognitive/reset", json={"session_id": sid}, headers=_basic("student_b", token_b))
    assert wrong_reset.status_code == 200
    assert wrong_reset.json() == {"reset": False}

    right_reset = client.post("/api/cognitive/reset", json={"session_id": sid}, headers=_basic("student_a", token_a))
    assert right_reset.status_code == 200
    assert right_reset.json() == {"reset": True}


def test_user_token_map_rejects_missing_or_wrong_token(monkeypatch):
    token = "C" * 43
    monkeypatch.setenv("FAHMYAR_REQUIRE_ACCESS_AUTH", "1")
    monkeypatch.setenv("FAHMYAR_USER_TOKENS_JSON", json.dumps({"student_a": hashlib.sha256(token.encode()).hexdigest()}))
    monkeypatch.delenv("FAHMYAR_ACCESS_USERNAME", raising=False)
    monkeypatch.delenv("FAHMYAR_ACCESS_PASSWORD", raising=False)
    client = TestClient(app)
    assert client.get("/").status_code == 401
    assert client.get("/", headers=_basic("student_a", "wrong-token")).status_code == 401
    assert client.get("/", headers=_basic("student_a", token)).status_code == 200


def test_malformed_user_token_map_fails_closed(monkeypatch):
    monkeypatch.setenv("FAHMYAR_REQUIRE_ACCESS_AUTH", "1")
    monkeypatch.setenv("FAHMYAR_USER_TOKENS_JSON", '{"student_a":"not-a-hash"}')
    monkeypatch.delenv("FAHMYAR_ACCESS_USERNAME", raising=False)
    monkeypatch.delenv("FAHMYAR_ACCESS_PASSWORD", raising=False)
    response = TestClient(app).get("/")
    assert response.status_code == 503
    assert "not-a-hash" not in response.text


def test_token_map_and_legacy_auth_cannot_be_mixed(monkeypatch):
    monkeypatch.setenv("FAHMYAR_REQUIRE_ACCESS_AUTH", "1")
    monkeypatch.setenv("FAHMYAR_USER_TOKENS_JSON", json.dumps({"student_a": "a" * 64}))
    monkeypatch.setenv("FAHMYAR_ACCESS_USERNAME", "legacy")
    monkeypatch.setenv("FAHMYAR_ACCESS_PASSWORD", "legacy-password")
    assert TestClient(app).get("/").status_code == 503
