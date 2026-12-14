"""APY-040: one staff member charges a table at a time. Fake pey only (demo_data)."""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import locks
from app.tests.test_cobros import env  # noqa: F401 - shared fixture (Mesa 4, Ana and Luis)


@pytest.fixture(autouse=True)
def free_locks():
    locks.cobros.reset()
    yield
    locks.cobros.reset()


def cobrar(body=None):
    return TestClient(app).post("/sesiones/1/cobrar", json=body)


def test_concurrent_cobrar_returns_409_with_holder(env):  # noqa: F811
    _engine, fake = env
    token = locks.cobros.acquire(locks.sesion_key(1), "Paco")
    assert token

    r = cobrar()
    assert r.status_code == 409
    assert r.json()["detail"] == "Paco ya está cobrando esta mesa"
    assert fake.charges == {}

    locks.cobros.release(locks.sesion_key(1), token)
    assert cobrar().status_code == 200
    assert len(fake.charges) == 2
    # the request released its own lock: a retry is not refused and keeps one cobro per person
    assert cobrar().status_code == 200
    assert len(fake.charges) == 2
    assert locks.cobros.holder(locks.sesion_key(1)) is None


def test_lock_expires_after_ttl():
    now = [0.0]
    lock = locks.SessionLocks(ttl_s=60, clock=lambda: now[0])
    paco = lock.acquire("k", "Paco")
    assert paco
    assert lock.acquire("k", "Memo") is None
    assert lock.holder("k") == "Paco"

    now[0] = 59.9
    assert lock.acquire("k", "Memo") is None

    now[0] = 60.0
    memo = lock.acquire("k", "Memo")
    assert memo and memo != paco
    assert lock.holder("k") == "Memo"
    lock.release("k", paco)  # a stale token never frees the new holder
    assert lock.holder("k") == "Memo"
    lock.release("k", memo)
    assert lock.holder("k") is None
