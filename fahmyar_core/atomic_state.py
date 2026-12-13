"""Atomic SQLite primitives for one-host admission and one-time receipt consumption.

SQLite coordinates processes sharing the same local filesystem. It is NOT a
multi-host/distributed database; cloud replicas need a shared atomic backend.
"""
from __future__ import annotations
from pathlib import Path
from contextlib import contextmanager
import sqlite3
import time
import uuid

from .state_store import AtomicStateBackend


class SQLiteAtomicStateStore(AtomicStateBackend):
    backend_scope = "single_host_sqlite"
    def __init__(self, path: str | Path, timeout_seconds: float = 2.0):
        self.path = Path(path).expanduser().resolve()
        self.timeout_seconds = timeout_seconds
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._session() as connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS consumed_receipts (
                    nonce TEXT PRIMARY KEY,
                    expires_at INTEGER NOT NULL
                )
            """)
            connection.execute("""
                CREATE TABLE IF NOT EXISTS worker_leases (
                    lease_id TEXT PRIMARY KEY,
                    expires_at INTEGER NOT NULL
                )
            """)
            connection.execute("CREATE INDEX IF NOT EXISTS idx_receipt_expiry ON consumed_receipts(expires_at)")
            connection.execute("CREATE INDEX IF NOT EXISTS idx_worker_expiry ON worker_leases(expires_at)")

    def _connect(self):
        connection = sqlite3.connect(
            str(self.path), timeout=self.timeout_seconds, isolation_level=None
        )
        connection.execute("PRAGMA busy_timeout = 2000")
        return connection

    @contextmanager
    def _session(self):
        connection = self._connect()
        try:
            yield connection
        finally:
            connection.close()

    def consume_receipt_once(self, nonce: str, expires_at: int, now: int | None = None) -> bool:
        current = int(time.time()) if now is None else int(now)
        if not nonce or expires_at <= current:
            return False
        with self._session() as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                connection.execute("DELETE FROM consumed_receipts WHERE expires_at <= ?", (current,))
                cursor = connection.execute(
                    "INSERT OR IGNORE INTO consumed_receipts(nonce, expires_at) VALUES (?, ?)",
                    (nonce, int(expires_at)),
                )
                connection.execute("COMMIT")
                return cursor.rowcount == 1
            except Exception:
                connection.execute("ROLLBACK")
                raise

    def acquire_worker_slot(self, limit: int, expires_at: int, now: int | None = None) -> str | None:
        current = int(time.time()) if now is None else int(now)
        if type(limit) is not int or not 1 <= limit <= 128 or expires_at <= current:
            raise ValueError("invalid_worker_admission_parameters")
        lease_id = uuid.uuid4().hex
        with self._session() as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                connection.execute("DELETE FROM worker_leases WHERE expires_at <= ?", (current,))
                active = connection.execute("SELECT COUNT(*) FROM worker_leases").fetchone()[0]
                if active >= limit:
                    connection.execute("COMMIT")
                    return None
                connection.execute(
                    "INSERT INTO worker_leases(lease_id, expires_at) VALUES (?, ?)",
                    (lease_id, int(expires_at)),
                )
                connection.execute("COMMIT")
                return lease_id
            except Exception:
                connection.execute("ROLLBACK")
                raise

    def release_worker_slot(self, lease_id: str) -> None:
        if not lease_id:
            return
        with self._session() as connection:
            connection.execute("DELETE FROM worker_leases WHERE lease_id = ?", (lease_id,))
