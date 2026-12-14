"""Optional PostgreSQL backend for shared atomic receipts and worker admission."""
from __future__ import annotations

import re
import time
import uuid
from typing import Any, Callable

from .state_store import AtomicStateBackend

_ADVISORY_LOCK_KEY = 731904260551


class PostgreSQLAtomicStateStore(AtomicStateBackend):
    """Atomic backend for replicas sharing one PostgreSQL primary.

    Requires the optional psycopg dependency and an operator-managed DSN.
    Never enabled unless FAHMYAR_GLOBAL_STATE_DSN is explicitly configured.
    """
    backend_scope = "shared_postgresql"

    def __init__(self, dsn: str, connect_timeout_seconds: int = 3,
                 _connect_factory: Callable[..., Any] | None = None) -> None:
        if not isinstance(dsn, str) or not re.match(r"^postgres(?:ql)?://", dsn) or len(dsn) > 4096:
            raise ValueError("postgres_dsn_invalid")
        if type(connect_timeout_seconds) is not int or not 1 <= connect_timeout_seconds <= 10:
            raise ValueError("postgres_connect_timeout_invalid")
        self._dsn = dsn
        self._connect_timeout_seconds = connect_timeout_seconds
        self._connect_factory = _connect_factory
        with self._connect() as conn:
            conn.execute("CREATE TABLE IF NOT EXISTS fahmyar_consumed_receipts (nonce TEXT PRIMARY KEY, expires_at BIGINT NOT NULL)")
            conn.execute("CREATE TABLE IF NOT EXISTS fahmyar_worker_leases (lease_id TEXT PRIMARY KEY, expires_at BIGINT NOT NULL)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_fahmyar_receipt_expiry ON fahmyar_consumed_receipts(expires_at)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_fahmyar_worker_expiry ON fahmyar_worker_leases(expires_at)")

    def _connect(self):
        if self._connect_factory is not None:
            return self._connect_factory(self._dsn, connect_timeout=self._connect_timeout_seconds)
        try:
            import psycopg
        except ImportError as exc:
            raise RuntimeError("postgres_optional_dependency_missing") from exc
        return psycopg.connect(self._dsn, connect_timeout=self._connect_timeout_seconds)

    def consume_receipt_once(self, nonce: str, expires_at: int, now: int | None = None) -> bool:
        current = int(time.time()) if now is None else int(now)
        if not isinstance(nonce, str) or not nonce or len(nonce) > 256 or type(expires_at) is not int or expires_at <= current:
            return False
        with self._connect() as conn:
            conn.execute("DELETE FROM fahmyar_consumed_receipts WHERE expires_at <= %s", (current,))
            cursor = conn.execute(
                "INSERT INTO fahmyar_consumed_receipts(nonce, expires_at) VALUES (%s, %s) "
                "ON CONFLICT (nonce) DO NOTHING RETURNING nonce", (nonce, expires_at)
            )
            return cursor.fetchone() is not None

    def acquire_worker_slot(self, limit: int, expires_at: int, now: int | None = None) -> str | None:
        current = int(time.time()) if now is None else int(now)
        if type(limit) is not int or not 1 <= limit <= 128 or type(expires_at) is not int or expires_at <= current:
            raise ValueError("invalid_worker_admission_parameters")
        lease_id = uuid.uuid4().hex
        with self._connect() as conn:
            conn.execute("SELECT pg_advisory_xact_lock(%s)", (_ADVISORY_LOCK_KEY,))
            conn.execute("DELETE FROM fahmyar_worker_leases WHERE expires_at <= %s", (current,))
            active = int(conn.execute("SELECT COUNT(*) FROM fahmyar_worker_leases").fetchone()[0])
            if active >= limit:
                return None
            conn.execute("INSERT INTO fahmyar_worker_leases(lease_id, expires_at) VALUES (%s, %s)", (lease_id, expires_at))
            return lease_id

    def release_worker_slot(self, lease_id: str) -> None:
        if not isinstance(lease_id, str) or not lease_id or len(lease_id) > 128:
            return
        with self._connect() as conn:
            conn.execute("DELETE FROM fahmyar_worker_leases WHERE lease_id = %s", (lease_id,))
