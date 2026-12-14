import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import multiprocessing

from fahmyar_core.atomic_state import SQLiteAtomicStateStore
from fahmyar_core.security_receipts import (
    ConsentContext, HMACSigningKeyRing, load_receipt_key_ring_from_env,
    issue_consent_receipt, verify_and_consume_consent_receipt,
)


def _try_acquire_slot_from_process(args):
    path, limit, expires_at, now = args
    store = SQLiteAtomicStateStore(path)
    return store.acquire_worker_slot(limit, expires_at, now) is not None


class _FakeRedisClient:
    def __init__(self):
        self.values = {}
        self.zsets = {}
        self.eval_result = 1
        self.last_script = ""

    def set(self, key, value, nx=False, ex=None):
        if nx and key in self.values:
            return None
        self.values[key] = (value, ex)
        return True

    def eval(self, script, numkeys, key, *args):
        self.last_script = script
        self.last_key = key
        self.last_args = args
        return self.eval_result

    def zrem(self, key, member):
        self.zsets.setdefault(key, set()).discard(member)
        return 1


class AtomicAdmissionAndReceiptTests(unittest.TestCase):
    def test_redis_adapter_uses_atomic_one_time_receipts_and_lua_leases(self):
        from fahmyar_core.atomic_state import RedisAtomicStateStore
        client = _FakeRedisClient()
        store = RedisAtomicStateStore(client)
        self.assertTrue(store.consume_receipt_once("nonce-one", 200, now=100))
        self.assertFalse(store.consume_receipt_once("nonce-one", 200, now=100))
        lease = store.acquire_worker_slot(2, 200, now=100)
        self.assertIsNotNone(lease)
        self.assertIn("ZREMRANGEBYSCORE", client.last_script)
        self.assertIn("ZADD", client.last_script)
        self.assertIn("ZCARD", client.last_script)
        client.eval_result = 0
        self.assertIsNone(store.acquire_worker_slot(2, 200, now=100))
        store.release_worker_slot(lease)

    def test_redis_adapter_rejects_invalid_worker_parameters(self):
        from fahmyar_core.atomic_state import RedisAtomicStateStore
        store = RedisAtomicStateStore(_FakeRedisClient())
        with self.assertRaises(ValueError):
            store.acquire_worker_slot(0, 200, now=100)
        self.assertFalse(store.consume_receipt_once("", 200, now=100))

    def test_worker_slots_are_atomic_and_released(self):
        with tempfile.TemporaryDirectory() as directory:
            store=SQLiteAtomicStateStore(Path(directory)/"state.db")
            first=store.acquire_worker_slot(1,200,now=100)
            self.assertIsNotNone(first)
            self.assertIsNone(store.acquire_worker_slot(1,200,now=100))
            store.release_worker_slot(first)
            self.assertIsNotNone(store.acquire_worker_slot(1,200,now=100))

    def test_worker_limit_is_atomic_across_processes_sharing_one_host_file(self):
        with tempfile.TemporaryDirectory() as directory:
            database = str(Path(directory) / "shared.db")
            SQLiteAtomicStateStore(database)  # Initialize schema before process fan-out.
            arguments = [(database, 2, 1000, 100) for _ in range(16)]
            with ProcessPoolExecutor(
                max_workers=4,
                mp_context=multiprocessing.get_context("spawn"),
            ) as pool:
                admitted = list(pool.map(_try_acquire_slot_from_process, arguments))
            self.assertEqual(sum(admitted), 2)

    def test_global_admission_store_failure_is_safe_and_releases_local_slot(self):
        from unittest.mock import Mock, patch
        from fahmyar_core.math_isolation import (
            MathIsolationError, _WORKER_SLOTS, execute_isolated_math_request,
        )
        broken_store=Mock()
        broken_store.acquire_worker_slot.side_effect=RuntimeError("private database detail")
        with patch(
            "fahmyar_core.math_isolation.configured_global_admission",
            return_value=(broken_store,1,"shared_host_sqlite"),
        ):
            with self.assertRaisesRegex(MathIsolationError,"math_global_admission_unavailable"):
                execute_isolated_math_request({"operation":"not-executed"})
        # The local semaphore must be released even though admission failed.
        self.assertTrue(_WORKER_SLOTS.acquire(blocking=False))
        _WORKER_SLOTS.release()

    def test_expired_worker_lease_is_pruned(self):
        with tempfile.TemporaryDirectory() as directory:
            store=SQLiteAtomicStateStore(Path(directory)/"state.db")
            self.assertIsNotNone(store.acquire_worker_slot(1,101,now=100))
            self.assertIsNotNone(store.acquire_worker_slot(1,200,now=102))

    def test_hmac_key_rotation_accepts_previous_key_until_removed(self):
        with tempfile.TemporaryDirectory() as directory:
            store = SQLiteAtomicStateStore(Path(directory) / "state.db")
            context = ConsentContext("p", "s", hashlib.sha256(b"payload").hexdigest(),
                "https://provider.example", "provider", "model", "purpose", ("operation_id",))
            old_ring = HMACSigningKeyRing("k1", {"k1": b"1" * 32})
            old_receipt = issue_consent_receipt(context, old_ring, now=100, ttl_seconds=60)
            rotated_ring = HMACSigningKeyRing("k2", {"k1": b"1" * 32, "k2": b"2" * 32})
            new_receipt = issue_consent_receipt(context, rotated_ring, now=101, ttl_seconds=60)
            self.assertTrue(verify_and_consume_consent_receipt(
                old_receipt, context, rotated_ring, store, now=110
            ).authorized)
            self.assertTrue(verify_and_consume_consent_receipt(
                new_receipt, context, rotated_ring, store, now=110
            ).authorized)
            retired_ring = HMACSigningKeyRing("k2", {"k2": b"2" * 32})
            removed = verify_and_consume_consent_receipt(
                issue_consent_receipt(context, old_ring, now=120), context,
                retired_ring, store, now=121,
            )
            self.assertEqual(removed.reason, "receipt_key_id_unknown")

    def test_receipt_key_ring_loads_only_valid_env_injected_secrets(self):
        import base64
        env = {
            "FAHMYAR_RECEIPT_ACTIVE_KEY_ID": "current",
            "FAHMYAR_RECEIPT_KEYS_JSON": json.dumps({
                "current": base64.urlsafe_b64encode(b"a" * 32).decode("ascii"),
                "previous": base64.urlsafe_b64encode(b"b" * 32).decode("ascii"),
            }),
        }
        ring = load_receipt_key_ring_from_env(env)
        self.assertEqual(ring.active_key_id, "current")
        self.assertEqual(ring.active_secret, b"a" * 32)
        with self.assertRaisesRegex(ValueError, "receipt_key_ring_configuration_invalid"):
            load_receipt_key_ring_from_env({
                "FAHMYAR_RECEIPT_ACTIVE_KEY_ID": "missing",
                "FAHMYAR_RECEIPT_KEYS_JSON": "{}",
            })

    def test_receipt_is_bound_and_one_use(self):
        with tempfile.TemporaryDirectory() as directory:
            store=SQLiteAtomicStateStore(Path(directory)/"state.db")
            context=ConsentContext("principal-1","session-1",hashlib.sha256(b"math").hexdigest(),
                "https://provider.example/api","provider-x","model-x","math reasoning",
                ("typed_math_ir","operation_id"))
            secret=b"x"*32
            token=issue_consent_receipt(context,secret,now=100,ttl_seconds=60)
            self.assertTrue(verify_and_consume_consent_receipt(token,context,secret,store,now=110).authorized)
            replay=verify_and_consume_consent_receipt(token,context,secret,store,now=111)
            self.assertFalse(replay.authorized)
            self.assertEqual(replay.reason,"receipt_replayed_or_expired")

    def test_changed_destination_or_content_invalidates_receipt(self):
        with tempfile.TemporaryDirectory() as directory:
            store=SQLiteAtomicStateStore(Path(directory)/"state.db")
            context=ConsentContext("p","s",hashlib.sha256(b"a").hexdigest(),
                "https://provider.example","provider-x","model-x","purpose",("operation_id",))
            token=issue_consent_receipt(context,b"s"*32,now=10)
            changed=ConsentContext("p","s",hashlib.sha256(b"b").hexdigest(),
                "https://provider.example","provider-x","model-x","purpose",("operation_id",))
            result=verify_and_consume_consent_receipt(token,changed,b"s"*32,store,now=11)
            self.assertFalse(result.authorized)
            self.assertEqual(result.reason,"receipt_request_binding_mismatch")

    def test_tampering_and_expiration_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            store=SQLiteAtomicStateStore(Path(directory)/"state.db")
            context=ConsentContext("p","s",hashlib.sha256(b"a").hexdigest(),
                "https://provider.example","provider-x","model-x","purpose",("operation_id",))
            token=issue_consent_receipt(context,b"s"*32,now=10,ttl_seconds=10)
            payload, signature = token.split(".", 1)
            changed_payload = ("A" if payload[0] != "A" else "B") + payload[1:]
            altered = changed_payload + "." + signature
            self.assertFalse(verify_and_consume_consent_receipt(altered,context,b"s"*32,store,now=11).authorized)
            self.assertFalse(verify_and_consume_consent_receipt(token,context,b"s"*32,store,now=20).authorized)

    def test_short_secret_and_unapproved_field_are_rejected(self):
        context=ConsentContext("p","s",hashlib.sha256(b"a").hexdigest(),
            "https://provider.example","provider-x","model-x","purpose",("raw_prompt",))
        with self.assertRaises(ValueError):
            issue_consent_receipt(context,b"short",now=1)
        approved=ConsentContext("p","s",hashlib.sha256(b"a").hexdigest(),
            "https://provider.example","provider-x","model-x","purpose",("operation_id",))
        with self.assertRaises(ValueError):
            issue_consent_receipt(approved,b"x"*32,now=1,ttl_seconds=301)


if __name__=="__main__": unittest.main()
