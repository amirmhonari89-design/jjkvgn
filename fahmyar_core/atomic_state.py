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


class SQLiteAtomicStateStore:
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



class RedisAtomicStateStore:
    """Optional multi-host atomic backend using Redis transactions/Lua scripts.

    The caller must supply a shared, authenticated Redis client configured with
    TLS, ACLs, network restrictions, and an appropriate persistence/failover
    policy. This class does not create a client or choose a cloud provider.
    """

    _ACQUIRE_SCRIPT = """
    local t = redis.call('TIME')
    local now = tonumber(t[1])
    redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', now)
    local active = redis.call('ZCARD', KEYS[1])
    local limit = tonumber(ARGV[2])
    if active >= limit then
        return 0
    end
    redis.call('ZADD', KEYS[1], ARGV[1], ARGV[3])
    local latest = redis.call('ZREVRANGE', KEYS[1], 0, 0, 'WITHSCORES')
    if latest and #latest >= 2 then
        redis.call('EXPIREAT', KEYS[1], tonumber(latest[2]))
    end
    return 1
    """

    def __init__(self, client, key_prefix: str = "fahmyar:atomic:v1:"):
        if not isinstance(key_prefix, str) or not key_prefix or len(key_prefix) > 100:
            raise ValueError("redis_atomic_key_prefix_invalid")
        required = ("set", "eval", "zrem")
        if any(not callable(getattr(client, name, None)) for name in required):
            raise TypeError("redis_client_missing_atomic_methods")
        self.client = client
        self.key_prefix = key_prefix

    def consume_receipt_once(self, nonce: str, expires_at: int, now: int | None = None) -> bool:
        current = int(time.time()) if now is None else int(now)
        if not isinstance(nonce, str) or not nonce or expires_at <= current:
            return False
        digest = __import__("hashlib").sha256(nonce.encode("utf-8")).hexdigest()
        ttl = int(expires_at) - current
        result = self.client.set(
            self.key_prefix + "receipt:" + digest,
            "1",
            nx=True,
            ex=ttl,
        )
        return bool(result)

    def acquire_worker_slot(self, limit: int, expires_at: int, now: int | None = None) -> str | None:
        current = int(time.time()) if now is None else int(now)
        if type(limit) is not int or not 1 <= limit <= 128 or expires_at <= current:
            raise ValueError("invalid_worker_admission_parameters")
        lease_id = __import__("uuid").uuid4().hex
        result = self.client.eval(
            self._ACQUIRE_SCRIPT,
            1,
            self.key_prefix + "worker_leases",
            int(expires_at),
            limit,
            lease_id,
        )
        return lease_id if int(result or 0) == 1 else None

    def release_worker_slot(self, lease_id: str) -> None:
        if not isinstance(lease_id, str) or not lease_id:
            return
        self.client.zrem(self.key_prefix + "worker_leases", lease_id)
