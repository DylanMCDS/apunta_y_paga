"""APY-123: escalera follow-up (timer, settlement through the ladder, durable link, link authz). Fake pey only."""

import base64
import hashlib
import hmac
import json
import time

import pytest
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
    r = TestClient(app).get(f"/cobros/{new.id}/link", cookies={mesa.COOKIE: mesa.sign_cookie(1)})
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


def test_timer_ignores_local_age_without_provider_confirmation(env):  # noqa: F811
    engine, pey = env
    send_pushes(engine, pey, age_s=escalera.EXPIRA_SEG + 60)
    pey.forced = CobroEstado.ENVIADO  # old, but pey still says ENVIADO
    with Session(engine) as s, pytest.raises(escalera.EscaleraRefused):  # manual path needs it too
        escalera.escalate(s, 1, 1, pey, FakeWhatsApp())
    with Session(engine) as s:
        assert escalera.escalate_due(s, pey, FakeWhatsApp()) == []
    assert [c.metodo for c in cobros_of(engine, 1)] == ["codi_push"]
    pey.forced = CobroEstado.CANCELADO  # a confirmed cancellation does escalate
    with Session(engine) as s:
        assert {e.cobro.participante_id for e in escalera.escalate_due(s, pey, FakeWhatsApp())} == {1, 2}
    assert cobros_of(engine, 1)[0].estado == "CANCELADO"


def test_timer_recovers_push_the_sweep_marked_expired(env):  # noqa: F811
    engine, pey = env
    send_pushes(engine, pey, age_s=escalera.timer_seconds() + 10)
    pey.forced = CobroEstado.EXPIRADO
    with Session(engine) as s:
        barrido.barrer(s, pey)  # the sweep marks every push EXPIRADO before the timer runs
    assert {c.estado for c in cobros_of(engine, 1)} == {"EXPIRADO"}
    with Session(engine) as s:
        done = {e.cobro.participante_id for e in escalera.escalate_due(s, pey, FakeWhatsApp())}
    assert done == {1, 2}
    old, new = cobros_of(engine, 1)
    assert old.estado == "EXPIRADO" and new.metodo == "link" and new.estado == "ENVIADO"
    with Session(engine) as s:  # no second link on the next pass
        assert escalera.escalate_due(s, pey, FakeWhatsApp()) == []


def test_live_timer_uses_business_key_without_global_key(env, monkeypatch):  # noqa: F811
    from app.routers import escalera as router

    engine, pey = env
    monkeypatch.setenv("PEY_API_KEY", "")
    get_settings.cache_clear()
    monkeypatch.setattr(router.db, "get_engine", lambda: engine)
    monkeypatch.setattr(router.llaves, "get_pey", lambda session, negocio_id: pey)
    monkeypatch.setattr(router, "get_whatsapp", lambda: FakeWhatsApp())
    send_pushes(engine, pey, age_s=200)
    pey.forced = CobroEstado.EXPIRADO
    router._run_once()
    assert [c.metodo for c in cobros_of(engine, 1)] == ["codi_push", "link"]


def test_orphan_link_payment_is_recorded_as_sobrepago(env):  # noqa: F811
    import pytest

    from app.services.pey.webhook import Payment

    engine, pey = env
    send_pushes(engine, pey, age_s=escalera.EXPIRA_SEG + 5)
    push = cobros_of(engine, 1)[0]

    class PaidMidway(StatusPey):
        def create_charge(self, req):
            with Session(engine) as other:
                assert escalera.apply_payment(other, 1, Payment(push.pey_referencia, push.monto))
                other.commit()
            return super().create_charge(req)

    pey2 = PaidMidway()
    pey2.charges, pey2.forced = pey.charges, pey.forced
    with Session(engine) as s, pytest.raises(escalera.EscaleraRefused):
        escalera.escalate(s, 1, 1, pey2, FakeWhatsApp())
    with Session(engine) as s:
        tipo = next(m for m in s.exec(select(db.MovimientoT)) if m.tipo.startswith("link_huerfano:"))
    ref = tipo.tipo.split(":", 1)[1]
    assert tipo.actor.startswith("https://")  # the orphan's URL is kept with its reference
    for _ in range(2):  # delivered twice: one record
        with Session(engine) as s:
            escalera.apply_payment(s, 1, Payment(ref, push.monto))
            s.commit()
    with Session(engine) as s:
        movs = s.exec(select(db.MovimientoT).where(db.MovimientoT.tipo == "sobrepago")).all()
    assert len(movs) == 1


def test_sweep_settles_orphan_link_without_webhook(env):  # noqa: F811
    import pytest

    from app.services.pey.webhook import Payment

    engine, pey = env
    send_pushes(engine, pey, age_s=escalera.EXPIRA_SEG + 5)
    push = cobros_of(engine, 1)[0]

    class PaidMidway(StatusPey):
        def create_charge(self, req):
            with Session(engine) as other:
                assert escalera.apply_payment(other, 1, Payment(push.pey_referencia, push.monto))
                other.commit()
            return super().create_charge(req)

    pey2 = PaidMidway()
    pey2.charges, pey2.forced = pey.charges, pey.forced
    with Session(engine) as s, pytest.raises(escalera.EscaleraRefused):
        escalera.escalate(s, 1, 1, pey2, FakeWhatsApp())
    with Session(engine) as s:
        mark = next(m for m in s.exec(select(db.MovimientoT)) if m.tipo.startswith("link_huerfano:"))
    ref = mark.tipo.split(":", 1)[1]
    key = next(k for k, c in pey2.charges.items() if c.reference == ref)
    pey2.charges[key] = pey2.charges[key].model_copy(update={"estado": CobroEstado.PAGADO})
    for _ in range(3):  # sweep only, no webhook delivery
        with Session(engine) as s:
            barrido.barrer(s, pey2)
    with Session(engine) as s:
        movs = s.exec(select(db.MovimientoT).where(db.MovimientoT.tipo == "sobrepago")).all()
    assert len(movs) == 1


def test_link_authz_holds_with_staff_auth_off(env, monkeypatch):  # noqa: F811
    from app.routers import escalera as router

    monkeypatch.delenv("STAFF_AUTH", raising=False)
    monkeypatch.setenv("SESSION_SECRET", "test-session-secret")
    monkeypatch.setattr(router, "get_whatsapp", lambda: FakeWhatsApp())
    get_settings.cache_clear()
    engine, pey = env
    _, new = _escalated(engine, pey)
    c = TestClient(app)
    url = f"/cobros/{new.id}/link"
    assert c.get(url).status_code in (401, 403, 404)  # anonymous
    assert c.get(url, cookies={mesa.COOKIE: mesa.sign_cookie(2)}).status_code in (403, 404)
    assert c.get(url, cookies={mesa.COOKIE: mesa.sign_cookie(1)}).status_code == 200
    assert c.post("/sesiones/1/cobros/1/link").status_code in (401, 403)


def test_sweep_records_real_link_payment_after_late_push_settlement(env):  # noqa: F811
    engine, pey = env
    _old, new = _escalated(engine, pey)
    pey.forced = CobroEstado.PAGADO  # the replaced push was paid: the link settles locally
    with Session(engine) as s:
        barrido.barrer(s, pey)
    pey.charges[new.idempotency_key] = pey.charges[new.idempotency_key].model_copy(
        update={"estado": CobroEstado.PAGADO}
    )  # now the customer also paid the link itself
    for _ in range(3):
        with Session(engine) as s:
            barrido.barrer(s, pey)
    with Session(engine) as s:
        movs = s.exec(select(db.MovimientoT).where(db.MovimientoT.tipo == "sobrepago")).all()
    assert len(movs) == 1 and movs[0].cobro_id == new.id


def test_post_link_requires_ownership_when_staff_auth_on(env, monkeypatch):  # noqa: F811
    from app.routers import escalera as router

    monkeypatch.setenv("STAFF_AUTH", "1")
    monkeypatch.setenv("SESSION_SECRET", "test-session-secret")
    monkeypatch.setattr(router, "get_whatsapp", lambda: FakeWhatsApp())  # never the real Cloud API
    get_settings.cache_clear()
    engine, pey = env
    send_pushes(engine, pey, age_s=escalera.EXPIRA_SEG + 5)
    url = "/sesiones/1/cobros/1/link"
    c = TestClient(app)
    assert c.post(url).status_code in (401, 403)  # anonymous
    assert c.post(url, cookies={mesa.COOKIE: mesa.sign_cookie(2)}).status_code in (401, 403)  # customer
    other = staff_auth.sign_session(staff_auth.Principal(2, 2, "operador"), now=time.time())
    assert c.post(url, cookies={staff_auth.COOKIE: other}).status_code == 403  # staff of another business
    assert len(cobros_of(engine, 1)) == 1
    staff = staff_auth.sign_session(staff_auth.Principal(1, 1, "operador"), now=time.time())
    r = c.post(url, cookies={staff_auth.COOKIE: staff})
    assert r.status_code == 200 and r.json()["link_url"]


def test_timer_does_not_link_error_or_rechazado_push(env):  # noqa: F811
    engine, pey = env
    send_pushes(engine, pey, age_s=escalera.EXPIRA_SEG + 60)
    for estado in (CobroEstado.ERROR, CobroEstado.RECHAZADO):
        pey.forced = estado
        with Session(engine) as s:
            assert escalera.escalate_due(s, pey, FakeWhatsApp()) == []
        assert [c.metodo for c in cobros_of(engine, 1)] == ["codi_push"]


def test_sweep_settles_orphan_link_with_business_key_only(env):  # noqa: F811
    import pytest

    from app.services.pey.webhook import Payment

    engine, pey = env
    send_pushes(engine, pey, age_s=escalera.EXPIRA_SEG + 5)
    push = cobros_of(engine, 1)[0]

    class PaidMidway(StatusPey):
        def create_charge(self, req):
            with Session(engine) as other:
                assert escalera.apply_payment(other, 1, Payment(push.pey_referencia, push.monto))
                other.commit()
            return super().create_charge(req)

    biz = PaidMidway()  # the business-key client: the only one that knows the link
    biz.charges, biz.forced = pey.charges, pey.forced
    with Session(engine) as s, pytest.raises(escalera.EscaleraRefused):
        escalera.escalate(s, 1, 1, biz, FakeWhatsApp())
    with Session(engine) as s:
        mark = next(m for m in s.exec(select(db.MovimientoT)) if m.tipo.startswith("link_huerfano:"))
    ref = mark.tipo.split(":", 1)[1]
    key = next(k for k, c in biz.charges.items() if c.reference == ref)
    biz.charges[key] = biz.charges[key].model_copy(update={"estado": CobroEstado.PAGADO})
    with Session(engine) as s:
        barrido.barrer(s, StatusPey(), pey_for=lambda negocio_id: biz if negocio_id == 1 else None)
    with Session(engine) as s:
        movs = s.exec(select(db.MovimientoT).where(db.MovimientoT.tipo == "sobrepago")).all()
    assert len(movs) == 1


def _orphan_with_business_client(engine, pey):
    import pytest

    from app.services.pey.webhook import Payment

    send_pushes(engine, pey, age_s=escalera.EXPIRA_SEG + 5)
    push = cobros_of(engine, 1)[0]

    class PaidMidway(StatusPey):
        def create_charge(self, req):
            with Session(engine) as other:
                assert escalera.apply_payment(other, 1, Payment(push.pey_referencia, push.monto))
                other.commit()
            return super().create_charge(req)

    biz = PaidMidway()
    biz.charges, biz.forced = pey.charges, pey.forced
    with Session(engine) as s, pytest.raises(escalera.EscaleraRefused):
        escalera.escalate(s, 1, 1, biz, FakeWhatsApp())
    with Session(engine) as s:
        mark = next(m for m in s.exec(select(db.MovimientoT)) if m.tipo.startswith("link_huerfano:"))
    ref = mark.tipo.split(":", 1)[1]
    key = next(k for k, c in biz.charges.items() if c.reference == ref)
    biz.charges[key] = biz.charges[key].model_copy(update={"estado": CobroEstado.PAGADO})
    return biz


def test_scheduled_sweep_without_global_key_settles_orphan_link(env, monkeypatch):  # noqa: F811
    from app.routers import barrido as router
    from app.services.pey import llaves

    engine, pey = env
    biz = _orphan_with_business_client(engine, pey)
    monkeypatch.delenv("PEY_API_KEY", raising=False)
    get_settings.cache_clear()
    monkeypatch.setattr(db, "get_engine", lambda: engine)
    monkeypatch.setattr(barrido, "SWEEP_HOUR", 0)  # the sweep hour has arrived
    monkeypatch.setattr(llaves, "get_pey", lambda _s, negocio_id: biz if negocio_id == 1 else None)
    assert router._run_once(None) is not None
    with Session(engine) as s:
        movs = s.exec(select(db.MovimientoT).where(db.MovimientoT.tipo == "sobrepago")).all()
    assert len(movs) == 1


def test_manual_sweep_endpoint_works_without_global_key(env, monkeypatch):  # noqa: F811
    from app.services.pey import llaves

    engine, pey = env
    biz = _orphan_with_business_client(engine, pey)
    monkeypatch.delenv("PEY_API_KEY", raising=False)
    get_settings.cache_clear()
    monkeypatch.setattr(llaves, "get_pey", lambda _s, negocio_id: biz if negocio_id == 1 else None)
    from app.routers import reconcile

    def session_override():
        with Session(engine) as s:
            yield s

    app.dependency_overrides[reconcile.get_session] = session_override
    try:
        res = TestClient(app).post("/internal/barrido")
    finally:
        app.dependency_overrides.pop(reconcile.get_session, None)
    assert res.status_code == 200
    with Session(engine) as s:
        movs = s.exec(select(db.MovimientoT).where(db.MovimientoT.tipo == "sobrepago")).all()
    assert len(movs) == 1


def test_sweep_uses_owning_business_client_for_ordinary_rows(env):  # noqa: F811
    engine, pey = env
    send_pushes(engine, pey, age_s=60)
    biz = StatusPey()
    biz.charges = pey.charges
    biz.forced = CobroEstado.PAGADO  # only the business client says paid
    with Session(engine) as s:
        out = barrido.barrer(s, StatusPey(), pey_for=lambda negocio_id: biz if negocio_id == 1 else None)
    assert out["corregidos"] >= 1
    assert all(c.estado == "PAGADO" for c in cobros_of(engine, 1))


def test_sweep_survives_key_lookup_failure(env):  # noqa: F811
    engine, pey = env
    send_pushes(engine, pey, age_s=60)

    def boom(_negocio_id):
        raise RuntimeError("bad ciphertext")

    with Session(engine) as s:
        out = barrido.barrer(s, pey, pey_for=boom)
    assert out["sin_respuesta"] >= 1 and out["corregidos"] == 0
