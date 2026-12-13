from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
import re
import threading
import time
import uuid
from typing import Any

_SESSION_ID = re.compile(r"^[A-Za-z0-9_-]{8,80}$")
_ALLOWED_ROLES = {"user", "assistant"}


@dataclass
class Session:
    messages: list[dict[str, Any]] = field(default_factory=list)
    touched_at: float = field(default_factory=time.monotonic)
    # A turn is serialized per session so two concurrent browser requests cannot
    # interleave messages and corrupt the provider's conversation order.
    turn_lock: threading.RLock = field(default_factory=threading.RLock, repr=False)
    # Stable authenticated principal owning this volatile session.
    owner_id: str = "local-dev"
    # Includes active turns and requests queued for turn_lock. Mutated under _lock.
    active_turns: int = 0
    # New turns are rejected while reset drains work already accepted.
    closing: bool = False


class InMemorySessionStore:
    """Bounded, volatile short-term conversation context.

    No disk writes are performed. Sessions expire automatically and the total
    number/size of sessions is capped to prevent unbounded process memory growth.
    """

    def __init__(self, ttl_seconds: int = 1800, max_messages: int = 16,
                 max_sessions: int = 256, max_history_chars: int = 50000):
        self.ttl_seconds = max(60, min(int(ttl_seconds), 86400))
        self.max_messages = max(4, min(int(max_messages), 40))
        self.max_sessions = max(8, min(int(max_sessions), 2048))
        self.max_history_chars = max(4000, min(int(max_history_chars), 100000))
        self._sessions: dict[str, Session] = {}
        self._lock = threading.RLock()
        self._condition = threading.Condition(self._lock)

    def _purge(self, now: float) -> None:
        # Never purge an active/queued turn or a session being reset.
        expired = [(key, item) for key, item in self._sessions.items()
                   if now - item.touched_at > self.ttl_seconds]
        for key, candidate in expired:
            if candidate.active_turns > 0 or candidate.closing:
                continue
            # Protect callers that hold turn_lock without an active reservation.
            if not candidate.turn_lock.acquire(blocking=False):
                continue
            try:
                current = self._sessions.get(key)
                if (current is candidate and candidate.active_turns == 0
                        and not candidate.closing
                        and now - candidate.touched_at > self.ttl_seconds):
                    del self._sessions[key]
            finally:
                candidate.turn_lock.release()

    def _make_room(self) -> None:
        if len(self._sessions) < self.max_sessions:
            return
        # Evict only sessions with no active/queued turns and no held turn lock.
        for key, candidate in sorted(self._sessions.items(), key=lambda item: item[1].touched_at):
            if candidate.active_turns > 0 or candidate.closing:
                continue
            if candidate.turn_lock.acquire(blocking=False):
                try:
                    if (self._sessions.get(key) is candidate
                            and candidate.active_turns == 0 and not candidate.closing):
                        del self._sessions[key]
                        return
                finally:
                    candidate.turn_lock.release()
        raise ValueError("session_capacity_reached")

    def get_or_create(self, session_id: str | None, *, active_turn: bool = False,
                      owner_id: str = "local-dev") -> tuple[str, Session]:
        if (not isinstance(owner_id, str) or not owner_id or len(owner_id) > 128
                or any(not (ch.isalnum() or ch in "_.:-") for ch in owner_id)):
            raise ValueError("invalid_session_owner")
        now = time.monotonic()
        with self._lock:
            self._purge(now)
            if session_id is not None and not _SESSION_ID.fullmatch(session_id):
                raise ValueError("invalid_session_id")
            key = session_id or uuid.uuid4().hex
            session = self._sessions.get(key)
            if session is None:
                self._make_room()
                session = Session(owner_id=owner_id)
                self._sessions[key] = session
            else:
                if session.owner_id != owner_id:
                    raise ValueError("session_owner_mismatch")
                if session.closing:
                    raise ValueError("session_reset_in_progress")
            if active_turn:
                # Reserve before waiting for turn_lock so queued turns cannot be purged.
                session.active_turns += 1
            session.touched_at = now
            return key, session

    def end_turn(self, session_id: str, session: Session) -> None:
        """Release a reservation after the caller has released session.turn_lock."""
        with self._condition:
            if self._sessions.get(session_id) is not session:
                # A reset can only remove the session after active_turns reaches zero.
                raise RuntimeError("session_lifecycle_identity_mismatch")
            if session.active_turns <= 0:
                raise RuntimeError("session_active_turn_underflow")
            session.active_turns -= 1
            session.touched_at = time.monotonic()
            self._condition.notify_all()

    def append(self, session_id: str, *messages: dict[str, Any], owner_id: str = "local-dev") -> None:
        normalized: list[dict[str, Any]] = []
        for message in messages:
            if not isinstance(message, dict) or message.get("role") not in _ALLOWED_ROLES:
                raise ValueError("invalid_stored_message")
            content = message.get("content")
            if not isinstance(content, str) or len(content) > 12000:
                raise ValueError("stored_message_out_of_bounds")
            item = {"role": message["role"], "content": content}
            # Defense in depth: session history is user-visible conversation
            # context only; never persist provider-internal reasoning fields.
            normalized.append(item)

        with self._lock:
            now = time.monotonic()
            self._purge(now)
            session = self._sessions.get(session_id)
            if session is None or session.owner_id != owner_id:
                raise KeyError("session_not_found")
            session.messages.extend(normalized)
            session.messages[:] = session.messages[-self.max_messages:]
            total = sum(len(item["content"]) for item in session.messages)
            while session.messages and total > self.max_history_chars:
                removed = session.messages.pop(0)
                total -= len(removed["content"])
            session.touched_at = time.monotonic()

    def snapshot(self, session_id: str, *, owner_id: str = "local-dev") -> list[dict[str, Any]]:
        with self._lock:
            now = time.monotonic()
            self._purge(now)
            session = self._sessions.get(session_id)
            if session is None or session.owner_id != owner_id:
                return []
            session.touched_at = now
            return deepcopy(session.messages)

    def reset(self, session_id: str, timeout_seconds: float = 30.0, *, owner_id: str = "local-dev") -> bool:
        """Close admission, drain accepted turns, then delete; timeout is non-destructive."""
        wait_seconds = float(timeout_seconds)
        if wait_seconds != wait_seconds or wait_seconds < 0:
            raise ValueError("invalid_reset_timeout")
        wait_seconds = min(wait_seconds, 300.0)
        deadline = time.monotonic() + wait_seconds
        with self._condition:
            self._purge(time.monotonic())
            session = self._sessions.get(session_id)
            if session is None or session.owner_id != owner_id or session.closing:
                return False
            session.closing = True
            while session.active_turns > 0:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    if self._sessions.get(session_id) is session:
                        session.closing = False
                        session.touched_at = time.monotonic()
                        self._condition.notify_all()
                    return False
                self._condition.wait(timeout=remaining)
            if self._sessions.get(session_id) is not session:
                return False

        # Do not hold the store lock while waiting on turn_lock; append/snapshot
        # need the store lock to finish. This also drains unreserved direct users.
        remaining = max(0.0, deadline - time.monotonic())
        acquired = session.turn_lock.acquire(timeout=remaining)
        if not acquired:
            with self._condition:
                if self._sessions.get(session_id) is session and session.closing:
                    session.closing = False
                    session.touched_at = time.monotonic()
                    self._condition.notify_all()
            return False
        try:
            with self._condition:
                if self._sessions.get(session_id) is not session:
                    return False
                if session.active_turns != 0:
                    # Defensive: no turn can normally be admitted while closing.
                    session.closing = False
                    session.touched_at = time.monotonic()
                    self._condition.notify_all()
                    return False
                del self._sessions[session_id]
                self._condition.notify_all()
                return True
        finally:
            session.turn_lock.release()
