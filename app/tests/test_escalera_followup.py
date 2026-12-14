"""APY-123: escalera follow-up (timer, settlement through the ladder, durable link, link authz). Fake pey only."""

import base64
import hashlib
import hmac
import json
import time

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app import db
from app.config import get_settings
from app.main import app
from app.routers import webhooks
from app.schemas import CobroEstado
from app.services import barrido, escalera, mesa, staff_auth
from app.services.whatsapp.fake import FakeWhatsApp
from app.tests.test_escalera import StatusPey, cobros_of, env, send_pushes  # noqa: F401

KEY = b"demo-webhook-key"
SECRET = "whsec_" + base64.b64encode(KEY).decode()


def _escalated(engine, pey):
    """A share whose push expired and was replaced by a link; returns (old push, link)."""
    send_pushes(engine, pey, age_s=escalera.EXPIRA_SEG + 5)
    with Session(engine) as s:
        escalera.escalate(s, 1, 1, pey, FakeWhatsApp())
    old, new = cobros_of(engine, 1)
    return old, new


def _post_paid(engine, tx: str, cents: int, msg_id: str):
    body = json.dumps(
        {"type": "codi.pn.payment_received", "transactionId": tx, "amount": cents / 100, "datePaid": int(time.time())}
    ).encode()
    ts = int(time.time())
    mac = hmac.new(KEY, f"{msg_id}.{ts}.".encode() + body, hashlib.sha256).digest()
    headers = {
        "webhook-id": msg_id,
        "webhook-timestamp": str(ts),
        "webhook-signature": "v1," + base64.b64encode(mac).decode(),
    }
    return TestClient(app).post("/webhooks/pey/1", content=body, headers=headers)


def test_pending_push_auto_escalates_on_timer(env):  # noqa: F811
    engine, pey = env
    send_pushes(engine, pey, age_s=escalera.timer_seconds() + 10)  # past the timer, push still payable
    wa = FakeWhatsApp()
    with Session(engine) as s:
        assert escalera.escalate_due(s, pey, wa) == []  # provider has not expired it: keep the push
    assert [c.metodo for c in cobros_of(engine, 1)] == ["codi_push"]
    pey.forced = CobroEstado.EXPIRADO  # provider expiry confirmed
    with Session(engine) as s:
        done = {e.cobro.participante_id for e in escalera.escalate_due(s, pey, wa)}
    assert done == {1, 2}
    old, new = cobros_of(engine, 1)
    assert old.estado == "EXPIRADO" and new.metodo == "link" and new.estado == "ENVIADO"
    with Session(engine) as s:  # a second pass is a no-op: one payable instrument per share
        assert escalera.escalate_due(s, pey, wa) == []
    assert len(cobros_of(engine, 1)) == 2
    assert 90 <= escalera.timer_seconds() <= 180


def test_webhook_settlement_goes_through_ladder(env, monkeypatch):  # noqa: F811
    monkeypatch.setenv("PEY_WEBHOOK_SECRET", SECRET)
    get_settings.cache_clear()
    engine, pey = env
    old, new = _escalated(engine, pey)
    def override():
        with Session(engine) as s:
            yield s

    app.dependency_overrides[webhooks.get_session] = override
    r = _post_paid(engine, old.pey_referencia, old.monto, "m-1")  # the replaced push is paid late
    assert r.status_code == 200 and r.json()["status"] == "ok"
    with Session(engine) as s:
        assert s.get(db.CobroT, new.id).estado == "PAGADO"  # settles the live link, not orphaned
    r = _post_paid(engine, new.pey_referencia, new.monto, "m-2")  # then the link is paid too
    assert r.status_code == 200
    with Session(engine) as s:
        tipos = [m.tipo for m in s.exec(select(db.MovimientoT).where(db.MovimientoT.cobro_id == new.id))]
        assert "sobrepago" in tipos


def test_sweep_settlement_goes_through_ladder(env):  # noqa: F811
    engine, pey = env
    _old, new = _escalated(engine, pey)
    pey.forced = CobroEstado.PAGADO  # pey reports the replaced push as paid
    with Session(engine) as s:
        out = barrido.barrer(s, pey)
    assert out["corregidos"] >= 1
    with Session(engine) as s:
        assert s.get(db.CobroT, new.id).estado == "PAGADO"
        again = barrido.barrer(s, pey)  # idempotent: no second late-payment movement
        assert again["corregidos"] == 0
        movs = s.exec(select(db.MovimientoT).where(db.MovimientoT.tipo == "pago_tardio_push")).all()
        assert len(movs) == 1


def test_link_url_survives_restart(env):  # noqa: F811
    engine, pey = env
    _old, new = _escalated(engine, pey)
    with Session(engine) as s:
        assert s.get(db.CobroT, new.id).link_url == f"https://fake.invalid/pay/{new.pey_referencia}"
    escalera.forget_links()  # a restart drops every in-memory cache
    r = TestClient(app).get(f"/cobros/{new.id}/link")
    assert r.status_code == 200 and r.json()["link_url"] == f"https://fake.invalid/pay/{new.pey_referencia}"


def test_get_link_requires_authorization(env, monkeypatch):  # noqa: F811
    monkeypatch.setenv("STAFF_AUTH", "1")
    monkeypatch.setenv("SESSION_SECRET", "test-session-secret")
    get_settings.cache_clear()
    engine, pey = env
    _, new = _escalated(engine, pey)
    url = f"/cobros/{new.id}/link"
    c = TestClient(app)
    assert c.get(url).status_code in (403, 404)  # anonymous
    owner = {mesa.COOKIE: mesa.sign_cookie(1)}  # participant 1 owns the share
    assert c.get(url, cookies=owner).status_code == 200
    stranger = {mesa.COOKIE: mesa.sign_cookie(2)}
    assert c.get(url, cookies=stranger).status_code in (403, 404)
    staff = staff_auth.sign_session(staff_auth.Principal(1, 1, "operador"), now=time.time())
    assert c.get(url, cookies={staff_auth.COOKIE: staff}).status_code == 200
    other = staff_auth.sign_session(staff_auth.Principal(2, 2, "operador"), now=time.time())
    assert c.get(url, cookies={staff_auth.COOKIE: other}).status_code in (403, 404)
