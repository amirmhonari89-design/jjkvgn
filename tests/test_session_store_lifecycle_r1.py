from __future__ import annotations

import asyncio
import threading
import time

import pytest

from fahmyar_core.cognitive.agent import CognitiveAgent
from fahmyar_core.cognitive.api import _ClosingStreamingResponse, _sse_events
from fahmyar_core.cognitive.session_store import InMemorySessionStore


def test_expired_session_with_active_turn_reservation_is_not_purged():
    store = InMemorySessionStore(ttl_seconds=60, max_sessions=8)
    sid, session = store.get_or_create(None, active_turn=True)
    session.touched_at = time.monotonic() - store.ttl_seconds - 1
    try:
        store.get_or_create(None)
        assert store._sessions.get(sid) is session
    finally:
        store.end_turn(sid, session)


def test_expired_session_with_queued_turn_reservations_is_not_purged():
    store = InMemorySessionStore(ttl_seconds=60, max_sessions=8)
    sid, session = store.get_or_create(None, active_turn=True)
    _, queued = store.get_or_create(sid, active_turn=True)
    assert queued is session and session.active_turns == 2
    session.touched_at = time.monotonic() - store.ttl_seconds - 1
    try:
        store.get_or_create(None)
        assert store._sessions.get(sid) is session
    finally:
        store.end_turn(sid, session)
        store.end_turn(sid, session)


def test_expired_session_locked_by_another_thread_is_not_purged():
    store = InMemorySessionStore(ttl_seconds=60, max_sessions=8)
    sid, session = store.get_or_create(None)
    acquired = threading.Event()
    release = threading.Event()

    def hold_lock():
        with session.turn_lock:
            acquired.set()
            release.wait(5)

    worker = threading.Thread(target=hold_lock, daemon=True)
    worker.start()
    try:
        assert acquired.wait(2)
        session.touched_at = time.monotonic() - store.ttl_seconds - 1
        store.get_or_create(None)
        assert store._sessions.get(sid) is session
    finally:
        release.set()
        worker.join(2)
    assert not worker.is_alive()


def test_reset_waits_for_active_turn_and_blocks_new_turns():
    store = InMemorySessionStore()
    sid, session = store.get_or_create(None, active_turn=True)
    reset_result = []
    reset_thread = threading.Thread(target=lambda: reset_result.append(store.reset(sid, 2)), daemon=True)
    reset_thread.start()
    deadline = time.monotonic() + 2
    while not session.closing and time.monotonic() < deadline:
        time.sleep(0.005)
    try:
        assert session.closing is True
        with pytest.raises(ValueError, match="session_reset_in_progress"):
            store.get_or_create(sid, active_turn=True)
    finally:
        store.end_turn(sid, session)
    reset_thread.join(2)
    assert not reset_thread.is_alive()
    assert reset_result == [True]
    assert sid not in store._sessions


def test_reset_timeout_reopens_admission_without_deleting_session():
    store = InMemorySessionStore()
    sid, session = store.get_or_create(None, active_turn=True)
    assert store.reset(sid, timeout_seconds=0.01) is False
    assert store._sessions.get(sid) is session
    assert session.closing is False
    _, second = store.get_or_create(sid, active_turn=True)
    assert second is session and session.active_turns == 2
    store.end_turn(sid, session)
    store.end_turn(sid, session)


def test_reset_timeout_reopens_session_when_unreserved_lock_is_held():
    store = InMemorySessionStore()
    sid, session = store.get_or_create(None)
    acquired = threading.Event()
    release = threading.Event()

    def hold_lock():
        with session.turn_lock:
            acquired.set()
            release.wait(5)

    worker = threading.Thread(target=hold_lock, daemon=True)
    worker.start()
    try:
        assert acquired.wait(2)
        assert store.reset(sid, timeout_seconds=0.01) is False
        assert store._sessions.get(sid) is session
        assert session.closing is False
    finally:
        release.set()
        worker.join(2)
    assert not worker.is_alive()


def test_capacity_eviction_never_removes_an_active_session():
    store = InMemorySessionStore(max_sessions=8)
    active_id, active_session = store.get_or_create(None, active_turn=True)
    for _ in range(7):
        store.get_or_create(None)
    active_session.touched_at = time.monotonic() - store.ttl_seconds - 1
    try:
        store.get_or_create(None)
        assert store._sessions.get(active_id) is active_session
        assert len(store._sessions) == 8
    finally:
        store.end_turn(active_id, active_session)


def test_agent_turn_releases_active_turn_reservation():
    store = InMemorySessionStore()
    agent = CognitiveAgent(provider=None, store=store)
    result = agent.turn("hello")
    assert result["status"] == "provider_error"
    sid = result["session_id"]
    assert store._sessions[sid].active_turns == 0


def test_closing_stream_generator_releases_active_turn_reservation():
    store = InMemorySessionStore()
    agent = CognitiveAgent(provider=None, store=store)
    stream = agent.stream_turn("hello")
    event = next(stream)
    sid = event["session_id"]
    assert store._sessions[sid].active_turns == 1
    stream.close()
    assert store._sessions[sid].active_turns == 0


def test_sse_wrapper_closes_its_source_iterator():
    closed = threading.Event()

    def source():
        try:
            yield {"type": "delta", "text": "x"}
            yield {"type": "done"}
        finally:
            closed.set()

    wrapped = _sse_events(source())
    next(wrapped)
    wrapped.close()
    assert closed.wait(1)


def test_streaming_response_closes_source_on_asgi_disconnect():
    closed = threading.Event()

    def source():
        try:
            yield "data: one\n\n"
            yield "data: two\n\n"
        finally:
            closed.set()

    response = _ClosingStreamingResponse(source(), media_type="text/event-stream")

    async def receive():
        return {"type": "http.disconnect"}

    async def send(message):
        if message["type"] == "http.response.body" and message.get("more_body"):
            raise OSError("simulated client disconnect")

    scope = {"type": "http", "asgi": {"spec_version": "2.4"}}
    with pytest.raises(Exception) as caught:
        asyncio.run(response(scope, receive, send))
    assert caught.value.__class__.__name__ == "ClientDisconnect"
    assert closed.wait(2)
