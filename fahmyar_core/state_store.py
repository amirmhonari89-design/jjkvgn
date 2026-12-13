"""Backend contracts for one-time receipts and global worker admission.

A production multi-replica backend must provide linearizable nonce insertion and
atomic capacity admission across every replica. The bundled SQLite implementation
is explicitly a same-host backend and must not advertise distributed guarantees.
"""
from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class AtomicStateBackend(Protocol):
    """Minimal protocol required by the security receipt and worker lease paths."""

    backend_scope: str

    def consume_receipt_once(self, nonce: str, expires_at: int, now: int | None = None) -> bool:
        """Return True for exactly one consumer of a live nonce."""
        ...

    def acquire_worker_slot(self, limit: int, expires_at: int, now: int | None = None) -> str | None:
        """Atomically admit one lease if current active leases are below limit."""
        ...

    def release_worker_slot(self, lease_id: str) -> None:
        """Release only the supplied lease; expired leases must be pruned safely."""
        ...


DISTRIBUTED_BACKEND_ACCEPTANCE = (
    "linearizable_nonce_uniqueness_across_replicas",
    "atomic_worker_capacity_admission_across_replicas",
    "bounded_lease_expiry_after_process_loss",
    "safe_behavior_on_backend_timeout_or_partition",
    "authenticated_transport_and_server_side_credentials",
    "race_and_failure_injection_tests",
)
