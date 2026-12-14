from __future__ import annotations
from contextlib import contextmanager
import pytest
from fahmyar_core.postgres_atomic_state import PostgreSQLAtomicStateStore


class Cursor:
    def __init__(self, row=None): self.row=row
    def fetchone(self): return self.row


class FakeDB:
    def __init__(self):
        self.receipts={}
        self.leases={}
        self.sql=[]
    @contextmanager
    def connect(self, dsn, *, connect_timeout):
        assert dsn == "postgresql://unit.test/db"
        assert connect_timeout == 3
        yield FakeConnection(self)


class FakeConnection:
    def __init__(self, db): self.db=db
    def execute(self, query, params=()):
        q=" ".join(query.split())
        self.db.sql.append(q)
        if q.startswith("DELETE FROM fahmyar_consumed_receipts"):
            now=params[0]; self.db.receipts={k:v for k,v in self.db.receipts.items() if v>now}
        elif q.startswith("INSERT INTO fahmyar_consumed_receipts"):
            nonce,expiry=params
            if nonce in self.db.receipts: return Cursor()
            self.db.receipts[nonce]=expiry; return Cursor((nonce,))
        elif q.startswith("DELETE FROM fahmyar_worker_leases WHERE expires_at"):
            now=params[0]; self.db.leases={k:v for k,v in self.db.leases.items() if v>now}
        elif q.startswith("SELECT COUNT(*) FROM fahmyar_worker_leases"):
            return Cursor((len(self.db.leases),))
        elif q.startswith("INSERT INTO fahmyar_worker_leases"):
            lease,expiry=params; self.db.leases[lease]=expiry
        elif q.startswith("DELETE FROM fahmyar_worker_leases WHERE lease_id"):
            self.db.leases.pop(params[0],None)
        return Cursor()


def make_store(db):
    return PostgreSQLAtomicStateStore("postgresql://unit.test/db", _connect_factory=db.connect)


def test_postgres_nonce_is_one_time():
    db=FakeDB(); store=make_store(db)
    assert store.consume_receipt_once("nonce",200,now=100)
    assert not store.consume_receipt_once("nonce",200,now=100)


def test_postgres_worker_slot_admission_and_release():
    db=FakeDB(); store=make_store(db)
    lease=store.acquire_worker_slot(1,200,now=100)
    assert lease
    assert store.acquire_worker_slot(1,200,now=100) is None
    store.release_worker_slot(lease)
    assert store.acquire_worker_slot(1,200,now=100)


def test_postgres_worker_admission_uses_transaction_advisory_lock():
    db=FakeDB(); store=make_store(db); db.sql.clear()
    assert store.acquire_worker_slot(2,200,now=100)
    assert any("pg_advisory_xact_lock" in q for q in db.sql)


def test_postgres_fails_closed_for_invalid_configuration():
    with pytest.raises(ValueError):
        PostgreSQLAtomicStateStore("not-a-postgres-dsn")
    db=FakeDB(); store=make_store(db)
    with pytest.raises(ValueError):
        store.acquire_worker_slot(0,200,now=100)


def test_configuration_selects_postgres_and_rejects_ambiguous_backends(monkeypatch):
    from fahmyar_core.math_isolation import configured_global_admission, MathIsolationError
    monkeypatch.setenv("FAHMYAR_GLOBAL_STATE_DSN","postgresql://unit.test/db")
    monkeypatch.delenv("FAHMYAR_GLOBAL_STATE_DB",raising=False)
    monkeypatch.setenv("FAHMYAR_GLOBAL_WORKER_LIMIT","4")
    monkeypatch.setattr(PostgreSQLAtomicStateStore,"__init__",lambda self,dsn:setattr(self,"seen_dsn",dsn))
    backend,limit,scope=configured_global_admission()
    assert backend.seen_dsn=="postgresql://unit.test/db"
    assert (limit,scope)==(4,"shared_postgresql")
    monkeypatch.setenv("FAHMYAR_GLOBAL_STATE_DB","/tmp/state.sqlite")
    with pytest.raises(MathIsolationError):
        configured_global_admission()
