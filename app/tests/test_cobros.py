"""APY-015: POST /sesiones/{id}/cobrar through the pey port. Fake data only (demo_data)."""

import base64
import hashlib
import hmac
import json
import time
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app import db
from app.config import get_settings
from app.main import app
from app.routers import cobros, webhooks
from app.services.pey.client import PeyClient, PeyError
from app.services.pey.fake import FakePey


@pytest.fixture(autouse=True)
def _no_dotenv(tmp_path, monkeypatch):
    """Settings uses env_ignore_empty, so PEY_API_KEY="" cannot mask a local .env key:
    run from a dir without .env so these tests are hermetic (APY-133)."""
    monkeypatch.chdir(tmp_path)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


class PushDownPey(FakePey):
    """Fake whose CoDi push always fails, to exercise the ladder."""

    def create_charge(self, req):
        if req.metodo == "codi_push":
            raise PeyError("push rechazado")
        return super().create_charge(req)


def build(engine, estado="CUENTA_PEDIDA"):
    with Session(engine) as s:
        s.add(db.NegocioT(id=1, nombre="El Fogón", giro="taqueria"))
        s.add(db.LugarT(id=4, negocio_id=1, nombre="Mesa 4", plano_x=1, plano_y=1))
        s.add(
            db.SesionT(
                id=1,
                lugar_id=4,
                estado=estado,
                propina_pct=10,
                abierta_en=datetime.now(UTC),
            )
        )
        s.add(
            db.ProductoT(
                id=1, negocio_id=1, nombre="Taco", tipo="plato", precio_base=9200
            )
        )
        for i, tel in (
            (1, "+5215500000001"),
            (2, "+5215500000002"),
            (3, "+5215500000003"),
        ):
            s.add(db.ClienteT(id=i, telefono_e164=tel, verificado_en=datetime.now(UTC)))
        s.commit()
        s.add(db.ParticipanteT(id=1, sesion_id=1, cliente_id=1))
        s.add(db.ParticipanteT(id=2, sesion_id=1, cliente_id=2))
        s.add(db.ParticipanteT(id=3, sesion_id=1, cliente_id=3, estado="inactivo"))
        s.add(
            db.CargoT(
                sesion_id=1, producto_id=1, cantidad=2, precio_unitario_congelado=9200
            )
        )
        s.commit()


@pytest.fixture
def env():
    get_settings.cache_clear()
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(engine)
    build(engine)

    def override():
        with Session(engine) as s:
            yield s

    fake = FakePey()
    app.dependency_overrides[cobros.get_session] = override
    app.dependency_overrides[cobros.get_pey] = lambda: fake
    yield engine, fake
    app.dependency_overrides.clear()
    get_settings.cache_clear()


def cobrar(body=None, sesion=1):
    return TestClient(app).post(f"/sesiones/{sesion}/cobrar", json=body)


def rows(engine):
    with Session(engine) as s:
        return s.exec(select(db.CobroT)).all(), s.get(db.SesionT, 1).estado


def test_creates_one_cobro_per_verified_participant(env):
    engine, fake = env
    r = cobrar()
    assert r.status_code == 200
    cs, estado = rows(engine)
    assert sorted(c.participante_id for c in cs) == [
        1,
        2,
    ]  # the inactive one is skipped
    assert estado == "COBRANDO"
    assert all(c.estado == "ENVIADO" and c.metodo == "codi_push" for c in cs)
    assert all(c.pey_referencia for c in cs)
    assert len({c.idempotency_key for c in cs}) == 2
    # 2 x $92.00 + 10% tip = $202.40 split in two
    assert sum(c.monto for c in cs) == 20240
    assert len(fake.charges) == 2


def test_refuses_charge_to_unverified_number(env):
    engine, fake = env
    r = cobrar({"participante_ids": [1, 3]})  # 3 is not an active participant
    assert r.status_code == 422
    cs, estado = rows(engine)
    assert cs == [] and estado == "CUENTA_PEDIDA" and fake.charges == {}
    assert cobrar({"participante_ids": [99]}).status_code == 422


def test_refuses_participant_whose_phone_was_never_verified(env):
    engine, fake = env
    with Session(engine) as s:
        c = s.get(db.ClienteT, 2)
        c.verificado_en = None
        s.add(c)
        s.commit()
    assert cobrar({"participante_ids": [1, 2]}).status_code == 422
    assert rows(engine)[0] == [] and fake.charges == {}
    r = cobrar()  # no explicit ids: only the verified participant is charged
    assert r.status_code == 200 and len(rows(engine)[0]) == 1


def test_refuses_session_not_opened_today(env):
    engine, fake = env
    with Session(engine) as s:
        sesion = s.get(db.SesionT, 1)
        sesion.abierta_en = datetime.now(UTC) - timedelta(days=2)
        s.add(sesion)
        s.commit()
    assert cobrar().status_code == 409
    assert rows(engine)[0] == [] and fake.charges == {}


def test_refuses_session_not_asked_for_bill(env):
    engine, _ = env
    with Session(engine) as s:
        sesion = s.get(db.SesionT, 1)
        sesion.estado = "ABIERTA"
        s.add(sesion)
        s.commit()
    assert cobrar().status_code == 409


def test_same_idempotency_key_does_not_call_pey_twice(env):
    engine, fake = env
    assert cobrar().status_code == 200
    assert cobrar().status_code == 200  # retry (double tap, network replay)
    cs, _ = rows(engine)
    assert len(cs) == 2 and len(fake.charges) == 2


def test_falls_back_to_qr_link_when_push_fails(env):
    engine, _ = env
    down = PushDownPey()
    app.dependency_overrides[cobros.get_pey] = lambda: down
    assert cobrar().status_code == 200
    cs, estado = rows(engine)
    assert all(c.metodo == "codi_qr" and c.estado == "ENVIADO" for c in cs)
    assert estado == "COBRANDO"


def test_all_methods_failing_returns_502_and_keeps_state(env):
    engine, _ = env

    class Dead(FakePey):
        def create_charge(self, req):
            raise PeyError("caído")

    app.dependency_overrides[cobros.get_pey] = lambda: Dead()
    assert cobrar().status_code == 502
    cs, estado = rows(engine)
    assert cs == [] and estado == "CUENTA_PEDIDA"


def test_real_client_sends_bearer_and_maps_push_response():
    import httpx

    from app.services.pey.client import PeyClient
    from app.services.pey.port import ChargeRequest

    seen = {}

    def handler(request):
        seen["auth"] = request.headers["authorization"]
        seen["path"] = request.url.path
        seen["body"] = request.read().replace(b" ", b"")
        return httpx.Response(200, json={"transactionId": "01TX", "codiId": "1"})

    client = PeyClient("test-key", transport=httpx.MockTransport(handler))
    charge = client.create_charge(
        ChargeRequest(
            idempotency_key="k",
            amount_cents=10120,
            metodo="codi_push",
            phone_e164="+5215500000001",
        )
    )
    assert charge.reference == "01TX"
    assert seen["auth"] == "Bearer test-key" and seen["path"] == "/codi/pn"
    assert b'"phoneNumber":"5500000001"' in seen["body"]
    assert b'"amount":101.2' in seen["body"]


def test_without_api_key_answers_503_not_a_fake_success(monkeypatch):
    monkeypatch.setenv("PEY_API_KEY", "")
    get_settings.cache_clear()
    app.dependency_overrides.clear()
    r = cobrar()
    assert r.status_code == 503
    assert r.json()["detail"] == "pey no configurado"
    get_settings.cache_clear()


# --- APY-029: DEMO_MODE without PEY_API_KEY uses the shared FakePey (demo_data) ---

WH_KEY = b"demo-webhook-key"
WH_SECRET = "whsec_" + base64.b64encode(WH_KEY).decode()


@pytest.fixture
def demo_env(monkeypatch):
    monkeypatch.setenv("PEY_API_KEY", "")
    monkeypatch.setenv("DEMO_MODE", "true")
    get_settings.cache_clear()
    cobros.demo_pey.cache_clear()
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(engine)
    build(engine)

    def override():
        with Session(engine) as s:
            yield s

    app.dependency_overrides[cobros.get_session] = override
    app.dependency_overrides[webhooks.get_session] = override
    app.dependency_overrides.pop(cobros.get_pey, None)
    yield engine
    app.dependency_overrides.clear()
    get_settings.cache_clear()
    cobros.demo_pey.cache_clear()


def test_demo_mode_without_key_uses_fake_pey(demo_env):
    r = cobrar()
    assert r.status_code == 200
    cs, estado = rows(demo_env)
    assert sorted(c.participante_id for c in cs) == [1, 2]
    assert all(c.pey_referencia.startswith("fake-") for c in cs)
    assert estado == "COBRANDO"


def test_demo_charge_is_flagged_demo_data(demo_env):
    r = cobrar()
    assert r.status_code == 200
    assert r.json()["demo_data"] is True


def test_real_key_wins_over_demo_mode(monkeypatch):
    monkeypatch.setenv("PEY_API_KEY", "test-key")
    monkeypatch.setenv("DEMO_MODE", "true")
    get_settings.cache_clear()
    app.dependency_overrides.clear()
    try:
        pey = cobros.get_pey()
        assert isinstance(pey, PeyClient)
        assert not isinstance(pey, FakePey)
    finally:
        get_settings.cache_clear()


def test_no_demo_no_key_still_503(monkeypatch):
    monkeypatch.setenv("PEY_API_KEY", "")
    monkeypatch.setenv("DEMO_MODE", "false")
    get_settings.cache_clear()
    app.dependency_overrides.clear()
    try:
        r = cobrar()
        assert r.status_code == 503
        assert r.json()["detail"] == "pey no configurado"
    finally:
        get_settings.cache_clear()


def test_demo_fake_is_one_shared_instance_per_process(demo_env):
    assert isinstance(cobros.get_pey(), FakePey)
    assert cobros.get_pey() is cobros.get_pey()


def test_demo_fake_charge_is_paid_by_signed_webhook(demo_env, monkeypatch):
    monkeypatch.setenv("PEY_WEBHOOK_SECRET", WH_SECRET)
    get_settings.cache_clear()
    assert cobrar().status_code == 200  # 2 x 101.20 on fake-1 and fake-2
    body = json.dumps(
        {
            "type": "codi.pn.payment_received",
            "transactionId": "fake-1",
            "amount": 101.2,
            "datePaid": int(time.time()),
        }
    ).encode()
    ts = int(time.time())
    mac = hmac.new(WH_KEY, f"demo-msg-1.{ts}.".encode() + body, hashlib.sha256)
    headers = {
        "webhook-id": "demo-msg-1",
        "webhook-timestamp": str(ts),
        "webhook-signature": "v1," + base64.b64encode(mac.digest()).decode(),
    }
    r = TestClient(app).post("/webhooks/pey/1", content=body, headers=headers)
    assert r.status_code == 200 and r.json()["status"] == "ok"
    cs, _ = rows(demo_env)
    estados = {c.pey_referencia: c.estado for c in cs}
    assert estados == {"fake-1": "PAGADO", "fake-2": "ENVIADO"}


# APY-032: «No me llegó» on a CoDi push re-issues that share as a CoDi QR.


def reissue(participante_id, sesion=1):
    return TestClient(app).post(f"/sesiones/{sesion}/cobros/{participante_id}/qr")


def expire_push(fake, participante_id=1, sesion=1, estado="EXPIRADO"):
    """pey reports the push as no longer payable (expired or rejected at the bank)."""
    fake.charges[f"sesion-{sesion}-participante-{participante_id}"].estado = estado


def test_reissue_push_as_qr_returns_qr_and_replaces_push_reference(env):
    engine, fake = env
    assert cobrar().status_code == 200
    expire_push(fake)
    push_ref = next(c.pey_referencia for c in rows(engine)[0] if c.participante_id == 1)
    r = reissue(1)
    assert r.status_code == 200
    body = r.json()
    assert body["cobro"]["metodo"] == "codi_qr" and body["cobro"]["estado"] == "ENVIADO"
    assert body["cobro"]["monto"] == 10120
    assert body["qr_url"] and body["demo_data"] is True
    cs, _ = rows(engine)
    mine = next(c for c in cs if c.participante_id == 1)
    assert mine.metodo == "codi_qr" and mine.pey_referencia != push_ref
    assert len(cs) == 2  # replaced in place: still one cobro per person
    with Session(engine) as s:
        tipos = [m.tipo for m in s.exec(select(db.MovimientoT)).all()]
    assert tipos == ["push_reemplazado_por_qr"]


def test_late_push_payment_after_reissue_is_not_recorded_twice(env):
    engine, fake = env
    assert cobrar().status_code == 200
    expire_push(fake)
    push_ref = next(c.pey_referencia for c in rows(engine)[0] if c.participante_id == 1)
    assert reissue(1).status_code == 200
    from app.services import ledger
    from app.services.pey.webhook import Payment

    with Session(engine) as s:
        events = ledger.apply_payment(
            s, 1, Payment(referencia=push_ref, amount_cents=10120)
        )
        s.commit()
    assert events is None
    assert all(c.estado == "ENVIADO" for c in rows(engine)[0])


def test_reissue_twice_does_not_create_a_second_qr_charge(env):
    _engine, fake = env
    assert cobrar().status_code == 200
    expire_push(fake)
    first = reissue(1).json()
    second = reissue(1)
    assert second.status_code == 200
    assert second.json()["cobro"]["pey_referencia"] == first["cobro"]["pey_referencia"]
    assert second.json()["qr_url"] == first["qr_url"]
    assert len(fake.charges) == 3  # 2 pushes + 1 QR


def test_reissue_refused_when_paid_or_missing(env):
    engine, fake = env
    assert reissue(1).status_code == 404  # nothing charged yet
    assert cobrar().status_code == 200
    with Session(engine) as s:
        c = s.exec(select(db.CobroT).where(db.CobroT.participante_id == 1)).one()
        c.estado = "PAGADO"
        s.add(c)
        s.commit()
    assert reissue(1).status_code == 409
    assert reissue(99).status_code == 404
    assert len(fake.charges) == 2


def test_reissue_refused_while_push_is_still_payable(env):
    engine, fake = env
    assert cobrar().status_code == 200
    r = reissue(1)  # pey still reports the push ENVIADO: a QR now could be paid on top of it
    assert r.status_code == 409
    assert len(fake.charges) == 2
    assert all(c.metodo == "codi_push" for c in rows(engine)[0])


def test_reissue_allowed_after_bank_rejected_the_push(env):
    _engine, fake = env
    assert cobrar().status_code == 200
    expire_push(fake, estado="RECHAZADO")
    assert reissue(1).status_code == 200


def test_reissue_refused_when_pey_cannot_confirm_push_state(env):
    _engine, fake = env
    assert cobrar().status_code == 200

    def boom(reference):
        raise NotImplementedError

    fake.get_charge = boom
    assert reissue(1).status_code == 409
    assert len(fake.charges) == 2


def test_real_client_get_charge_maps_transaction_status():
    import httpx

    from app.services.pey.client import PeyClient

    status = {"value": "PENDING"}
    seen = {}

    def handler(request):
        seen["path"] = request.url.path
        return httpx.Response(200, json={"id": "01TX", "status": status["value"], "amount": 101.2})

    client = PeyClient("test-key", transport=httpx.MockTransport(handler))
    charge = client.get_charge("01TX")
    assert seen["path"] == "/transaction/01TX"
    assert charge.reference == "01TX" and charge.amount_cents == 10120
    assert charge.estado == "ENVIADO"
    status["value"] = "PAID"
    assert client.get_charge("01TX").estado == "PAGADO"


def test_reissue_allowed_once_push_validity_has_passed(env):
    engine, _fake = env
    assert cobrar().status_code == 200  # pey still says PENDING: expiry is local (docs/spikes/pey-codi.md)
    with Session(engine) as s:
        c = s.exec(select(db.CobroT).where(db.CobroT.participante_id == 1)).one()
        c.enviado_en = datetime.now(UTC) - timedelta(seconds=400)
        s.add(c)
        s.commit()
    r = reissue(1)
    assert r.status_code == 200 and r.json()["cobro"]["metodo"] == "codi_qr"


def _real_pey_double():
    """PeyClient over a local transport: push PENDING, QR creation returns its qrString once."""
    import httpx

    from app.services.pey.client import PeyClient

    calls = []

    def handler(request):
        calls.append((request.method, request.url.path))
        if request.url.path == "/codi/pn":
            return httpx.Response(200, json={"transactionId": f"01PN{len(calls)}", "codiId": "1"})
        if request.url.path == "/codi/qr":
            return httpx.Response(200, json={"id": "01QR", "qrString": "CODI-QR-PAYLOAD"})
        if request.url.path.startswith("/transaction/01PN"):
            return httpx.Response(200, json={"id": "01PN", "status": "PENDING", "amount": 101.2})
        return httpx.Response(404, json={})

    return PeyClient("test-key", transport=httpx.MockTransport(handler)), calls


def _age_push(engine, participante_id=1, seconds=400):
    with Session(engine) as s:
        c = s.exec(select(db.CobroT).where(db.CobroT.participante_id == participante_id)).one()
        c.enviado_en = datetime.now(UTC) - timedelta(seconds=seconds)
        s.add(c)
        s.commit()


def test_reissue_retry_with_real_client_returns_the_same_qr(env):
    engine, _fake = env
    client, calls = _real_pey_double()
    app.dependency_overrides[cobros.get_pey] = lambda: client
    assert cobrar().status_code == 200
    _age_push(engine)
    first = reissue(1)
    assert first.status_code == 200 and first.json()["qr_url"] == "CODI-QR-PAYLOAD"
    second = reissue(1)
    assert second.status_code == 200
    assert second.json()["qr_url"] == "CODI-QR-PAYLOAD"
    assert [c for c in calls if c[1] == "/codi/qr"] == [("POST", "/codi/qr")]  # one QR charge


def test_reissue_retry_without_the_qr_payload_is_409_not_an_empty_200(env):
    engine, _fake = env
    client, calls = _real_pey_double()
    app.dependency_overrides[cobros.get_pey] = lambda: client
    assert cobrar().status_code == 200
    _age_push(engine)
    assert reissue(1).status_code == 200
    from app.services import cobros as cobros_service

    cobros_service.forget_qr_payloads()  # e.g. the process restarted
    r = reissue(1)
    assert r.status_code == 409
    assert [c for c in calls if c[1] == "/codi/qr"] == [("POST", "/codi/qr")]


def test_concurrent_reissue_creates_only_one_qr(env):
    import httpx

    from app.services.pey.client import PeyClient

    engine, _fake = env
    qr_posts, inner = [], {}

    def handler(request):
        if request.url.path == "/codi/pn":
            return httpx.Response(200, json={"transactionId": f"01PN{len(qr_posts)}x{id(request)}"})
        if request.url.path.startswith("/transaction/"):
            return httpx.Response(200, json={"id": "01PN", "status": "PENDING", "amount": 101.2})
        if request.url.path == "/codi/qr":
            qr_posts.append(request)
            if len(qr_posts) == 1:  # a second «No me llegó» arrives while pey creates the first QR
                inner["r"] = reissue(1)
            return httpx.Response(200, json={"id": f"01QR{len(qr_posts)}", "qrString": "QR"})
        return httpx.Response(404, json={})

    client = PeyClient("test-key", transport=httpx.MockTransport(handler))
    app.dependency_overrides[cobros.get_pey] = lambda: client
    assert cobrar().status_code == 200
    _age_push(engine)
    assert reissue(1).status_code == 200
    assert inner["r"].status_code == 409
    assert len(qr_posts) == 1  # never two payable QRs for one share
