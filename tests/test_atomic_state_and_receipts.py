import hashlib
import tempfile
import unittest
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import multiprocessing

from fahmyar_core.atomic_state import SQLiteAtomicStateStore
from fahmyar_core.security_receipts import (
    ConsentContext, ReceiptKeyRing, issue_consent_receipt, verify_and_consume_consent_receipt,
    issue_consent_receipt_with_keyring, verify_and_consume_consent_receipt_with_keyring,
)


def _try_acquire_slot_from_process(args):
    path, limit, expires_at, now = args
    store = SQLiteAtomicStateStore(path)
    return store.acquire_worker_slot(limit, expires_at, now) is not None


def _try_consume_receipt_from_process(args):
    path, nonce, expires_at, now = args
    store = SQLiteAtomicStateStore(path)
    return store.consume_receipt_once(nonce, expires_at, now)


class AtomicAdmissionAndReceiptTests(unittest.TestCase):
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

    def test_receipt_nonce_is_consumed_once_across_processes_on_one_host(self):
        with tempfile.TemporaryDirectory() as directory:
            database = str(Path(directory) / "receipt-race.db")
            SQLiteAtomicStateStore(database)  # Initialize before simultaneous workers.
            arguments = [
                (database, "shared-receipt-nonce-00000001", 1000, 100)
                for _ in range(16)
            ]
            with ProcessPoolExecutor(
                max_workers=4,
                mp_context=multiprocessing.get_context("spawn"),
            ) as pool:
                decisions = list(pool.map(_try_consume_receipt_from_process, arguments))
            self.assertEqual(sum(decisions), 1)

    def test_receipt_storage_failure_fails_closed_without_backend_detail(self):
        from unittest.mock import Mock
        context = ConsentContext(
            "principal", "session", hashlib.sha256(b"payload").hexdigest(),
            "https://provider.example", "provider", "model", "purpose", ("operation_id",),
        )
        token = issue_consent_receipt(context, b"x" * 32, now=100, ttl_seconds=60)
        broken_store = Mock()
        broken_store.consume_receipt_once.side_effect = RuntimeError("private database detail")
        decision = verify_and_consume_consent_receipt(
            token, context, b"x" * 32, broken_store, now=110,
        )
        self.assertFalse(decision.authorized)
        self.assertEqual(decision.reason, "atomic_nonce_store_unavailable")
        self.assertNotIn("private database detail", decision.reason)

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


class ReceiptKeyRingRotationTests(unittest.TestCase):
    def test_receipt_key_rotation_accepts_old_key_during_overlap_and_issues_with_active_key(self):
        with tempfile.TemporaryDirectory() as directory:
            store = SQLiteAtomicStateStore(Path(directory) / "state.db")
            context = ConsentContext(
                "principal", "session", hashlib.sha256(b"payload").hexdigest(),
                "https://provider.example", "provider", "model", "purpose", ("operation_id",),
            )
            old_key, new_key = b"o" * 32, b"n" * 32
            old_ring = ReceiptKeyRing("key-2026-01", {"key-2026-01": old_key})
            old_token = issue_consent_receipt_with_keyring(context, old_ring, now=100, ttl_seconds=60)

            rotated = ReceiptKeyRing("key-2026-02", {
                "key-2026-01": old_key,
                "key-2026-02": new_key,
            })
            old_decision = verify_and_consume_consent_receipt_with_keyring(
                old_token, context, rotated, store, now=110
            )
            self.assertTrue(old_decision.authorized)

            new_token = issue_consent_receipt_with_keyring(context, rotated, now=110, ttl_seconds=60)
            new_decision = verify_and_consume_consent_receipt_with_keyring(
                new_token, context, rotated, store, now=120
            )
            self.assertTrue(new_decision.authorized)

            retired = ReceiptKeyRing("key-2026-02", {"key-2026-02": new_key})
            retired_decision = verify_and_consume_consent_receipt_with_keyring(
                issue_consent_receipt_with_keyring(context, old_ring, now=130, ttl_seconds=30),
                context, retired, store, now=131,
            )
            self.assertFalse(retired_decision.authorized)
            self.assertEqual(retired_decision.reason, "receipt_key_unknown")

    def test_keyring_can_verify_legacy_v1_only_when_legacy_secret_is_explicit(self):
        with tempfile.TemporaryDirectory() as directory:
            store = SQLiteAtomicStateStore(Path(directory) / "state.db")
            context = ConsentContext(
                "p", "s", hashlib.sha256(b"payload").hexdigest(),
                "https://provider.example", "provider", "model", "purpose", ("operation_id",),
            )
            legacy = b"l" * 32
            token = issue_consent_receipt(context, legacy, now=10, ttl_seconds=30)
            ring = ReceiptKeyRing("current", {"current": b"c" * 32})
            blocked = verify_and_consume_consent_receipt_with_keyring(token, context, ring, store, now=11)
            self.assertFalse(blocked.authorized)
            self.assertEqual(blocked.reason, "legacy_receipt_key_unavailable")
            accepted = verify_and_consume_consent_receipt_with_keyring(
                token, context, ring, store, now=11, legacy_secret=legacy,
            )
            self.assertTrue(accepted.authorized)

    def test_keyring_validation_rejects_missing_active_and_short_keys(self):
        with self.assertRaisesRegex(ValueError, "receipt_active_key_missing"):
            ReceiptKeyRing("missing", {"old": b"x" * 32})
        with self.assertRaisesRegex(ValueError, "receipt_key_material_too_short"):
            ReceiptKeyRing("active", {"active": b"short"})

    def test_sqlite_backend_scope_is_explicitly_single_host(self):
        from fahmyar_core.state_store import AtomicStateBackend
        with tempfile.TemporaryDirectory() as directory:
            store = SQLiteAtomicStateStore(Path(directory) / "state.db")
            self.assertTrue(isinstance(store, AtomicStateBackend))
            self.assertEqual(store.backend_scope, "single_host_sqlite")
