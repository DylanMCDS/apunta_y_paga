"""APY-054: push -> link escalation, one active cobro per share, overpayment. Fake data only."""

from datetime import UTC, datetime, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app import db
from app.config import get_settings
from app.main import app
from app.routers import cobros
from app.schemas import CobroEstado
from app.services import escalera, mesa
from app.services.pey.client import PeyClient
from app.services.pey.fake import FakePey
from app.services.pey.webhook import Payment
from app.services.whatsapp.fake import FakeWhatsApp
from app.tests.test_cobros import build


class StatusPey(FakePey):
    """Fake whose get_charge reports a forced estado for push references."""

    def __init__(self, estado=CobroEstado.ENVIADO):
        super().__init__()
        self.forced = estado

    def get_charge(self, reference):
        charge = super().get_charge(reference)
        if charge.metodo == "codi_push":
            return charge.model_copy(update={"estado": self.forced})
        return charge


@pytest.fixture
def env():
    get_settings.cache_clear()
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(engine)
    build(engine)
    with Session(engine) as s:  # participant 1 accepted WhatsApp, 2 did not
        s.get(db.ClienteT, 1).acepta_whatsapp = True
        s.commit()
    pey = StatusPey()

    def override():
        with Session(engine) as s:
            yield s

    app.dependency_overrides[cobros.get_session] = override
    app.dependency_overrides[cobros.get_pey] = lambda: pey
    escalera.forget_links()
    yield engine, pey
    app.dependency_overrides.clear()
    get_settings.cache_clear()


def send_pushes(engine, pey, age_s=0):
    if age_s > escalera.EXPIRA_SEG:
        pey.forced = CobroEstado.EXPIRADO  # pey confirms the aged push is dead
    with Session(engine) as s:
        from app.services import cobros as service

        service.charge_session(s, 1, pey, None)
        for c in s.exec(select(db.CobroT)):
            c.enviado_en = datetime.now(UTC) - timedelta(seconds=age_s)
            s.add(c)
        s.commit()


def cobros_of(engine, pid):
    with Session(engine) as s:
        return s.exec(
            select(db.CobroT).where(db.CobroT.participante_id == pid).order_by(db.CobroT.id)
        ).all()


def test_expired_push_escalates_to_link(env):
    engine, pey = env
    send_pushes(engine, pey, age_s=escalera.EXPIRA_SEG + 5)
    wa = FakeWhatsApp()
    with Session(engine) as s:
        out = escalera.escalate(s, 1, 1, pey, wa)
    old, new = cobros_of(engine, 1)
    assert old.estado == "EXPIRADO"
    assert new.estado == "ENVIADO" and new.metodo == "link"
    assert new.reemplaza_a_cobro_id == old.id and new.monto == old.monto
    assert out.link_url == f"https://fake.invalid/pay/{new.pey_referencia}"
    assert wa.sent and wa.sent[0][0] == "+5215500000001" and out.link_url in wa.sent[0][1]
    r = TestClient(app).get(f"/cobros/{new.id}/link", cookies={mesa.COOKIE: mesa.sign_cookie(1)})
    assert r.status_code == 200 and r.json()["link_url"] == out.link_url


def test_push_still_valid_is_not_escalated(env):
    engine, pey = env
    send_pushes(engine, pey, age_s=5)
    with Session(engine) as s, pytest.raises(escalera.EscaleraRefused) as e:
        escalera.escalate(s, 1, 1, pey, FakeWhatsApp())
    assert e.value.status == 409
    assert len(cobros_of(engine, 1)) == 1


def test_not_enrolled_push_escalates_immediately(env):
    engine, pey = env
    send_pushes(engine, pey, age_s=1)
    pey.forced = CobroEstado.RECHAZADO  # pey: phone not enrolled in CoDi
    wa = FakeWhatsApp()
    with Session(engine) as s:
        out = escalera.escalate(s, 1, 2, pey, wa)
    old, new = cobros_of(engine, 2)
    assert old.estado == "ERROR" and new.metodo == "link" and new.estado == "ENVIADO"
    assert wa.sent == []  # participant 2 never accepted WhatsApp: the page shows the link
    assert out.link_url and out.sent_whatsapp is False


def test_only_one_active_cobro_per_participant(env):
    engine, pey = env
    send_pushes(engine, pey, age_s=escalera.EXPIRA_SEG + 5)
    wa = FakeWhatsApp()
    with Session(engine) as s:
        first = escalera.escalate(s, 1, 1, pey, wa)
    with Session(engine) as s:
        again = escalera.escalate(s, 1, 1, pey, wa)
    assert again.cobro.id == first.cobro.id and again.link_url == first.link_url
    links = [c for c in cobros_of(engine, 1) if c.metodo == "link"]
    assert len(links) == 1
    assert len([c for c in cobros_of(engine, 1) if c.estado == "ENVIADO"]) == 1
    assert len(wa.sent) == 1  # the retry did not message the customer twice
    assert len([c for c in pey.charges.values() if c.metodo == "link"]) == 1


def test_paid_push_is_never_replaced(env):
    engine, pey = env
    send_pushes(engine, pey, age_s=escalera.EXPIRA_SEG + 5)
    pey.forced = CobroEstado.PAGADO
    with Session(engine) as s, pytest.raises(escalera.EscaleraRefused) as e:
        escalera.escalate(s, 1, 1, pey, FakeWhatsApp())
    assert e.value.status == 409 and len(cobros_of(engine, 1)) == 1


def test_double_payment_records_overpayment(env):
    engine, pey = env
    send_pushes(engine, pey, age_s=escalera.EXPIRA_SEG + 5)
    with Session(engine) as s:
        escalera.escalate(s, 1, 1, pey, FakeWhatsApp())
    old, new = cobros_of(engine, 1)
    pay_old = Payment(old.pey_referencia, old.monto)
    pay_new = Payment(new.pey_referencia, new.monto)
    with Session(engine) as s:  # the late push is paid first: it settles the live link cobro
        assert escalera.apply_payment(s, 1, pay_old)
        s.commit()
    with Session(engine) as s:  # then the link is paid as well
        events = escalera.apply_payment(s, 1, pay_new)
        s.commit()
    assert events and events[0][4]["alerta"] == "sobrepago"
    with Session(engine) as s:
        movs = s.exec(select(db.MovimientoT).where(db.MovimientoT.cobro_id == new.id)).all()
        assert sorted(m.tipo for m in movs) == ["cobro_pagado", "sobrepago"]
        assert next(m for m in movs if m.tipo == "sobrepago").monto == new.monto
        assert s.get(db.CobroT, new.id).estado == "PAGADO"


def test_link_charge_posts_payment_link_create():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["path"], seen["body"] = request.url.path, request.read()
        return httpx.Response(200, json={"id": "01LINK", "url": "https://pay.pey.mx/01LINK"})

    client = PeyClient("k", transport=httpx.MockTransport(handler), success_url="https://x.test/ok")
    from app.services.pey.port import ChargeRequest

    charge = client.create_charge(
        ChargeRequest(idempotency_key="k-link", amount_cents=10120, metodo="link")
    )
    assert seen["path"] == "/payment-link/create"
    assert b'"amount":101.2' in seen["body"].replace(b" ", b"")
    assert b'"clientReferenceId":"k-link"' in seen["body"].replace(b" ", b"")
    assert charge.reference == "01LINK" and charge.link_url == "https://pay.pey.mx/01LINK"


@pytest.mark.parametrize(
    "status,expected",
    [
        ("REJECTED", CobroEstado.RECHAZADO),
        ("DECLINED", CobroEstado.RECHAZADO),
        ("NOT_ENROLLED", CobroEstado.RECHAZADO),
        ("FAILED", CobroEstado.ERROR),
        ("EXPIRED", CobroEstado.EXPIRADO),
    ],
)
def test_adapter_surfaces_declined_push_status(status, expected):
    """#985: a declined / not-enrolled push is reported, not raised, so the fallback is reachable."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"id": "T1", "amount": 10.0, "status": status})

    client = PeyClient("k", transport=httpx.MockTransport(handler))
    assert client.get_charge("T1").estado == expected


def test_push_before_provider_expiry_is_kept(env):
    engine, pey = env
    send_pushes(engine, pey, age_s=130)  # pey keeps the push payable up to PUSH_VALIDITY_S
    with Session(engine) as s, pytest.raises(escalera.EscaleraRefused) as e:
        escalera.escalate(s, 1, 1, pey, FakeWhatsApp())
    assert e.value.status == 409 and len(cobros_of(engine, 1)) == 1


def test_reissue_claim_blocks_link_escalation(env):
    from app.services.cobros import REISSUING

    engine, pey = env
    send_pushes(engine, pey, age_s=escalera.EXPIRA_SEG + 5)
    with Session(engine) as s:
        c = cobros_of(engine, 1)[0]
        s.get(db.CobroT, c.id).pey_referencia = REISSUING + c.pey_referencia
        s.commit()
    with Session(engine) as s, pytest.raises(escalera.EscaleraRefused) as e:
        escalera.escalate(s, 1, 1, pey, FakeWhatsApp())
    assert e.value.status == 409
    assert [c.metodo for c in cobros_of(engine, 1)] == ["codi_push"]


def test_link_needs_https_public_base_url(monkeypatch):
    from app.services.pey.client import PeyError
    from app.services.pey.port import ChargeRequest

    req = ChargeRequest(idempotency_key="k", amount_cents=100, metodo="link")
    monkeypatch.setenv("PUBLIC_BASE_URL", "http://localhost:8000")
    get_settings.cache_clear()
    client = PeyClient("k", transport=httpx.MockTransport(lambda r: httpx.Response(500)))
    with pytest.raises(PeyError):
        client.create_charge(req)
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://app.example.test")
    get_settings.cache_clear()
    seen = {}

    def handler(request):
        seen["body"] = request.read()
        return httpx.Response(200, json={"id": "L1", "url": "https://pay.pey.mx/L1"})

    PeyClient("k", transport=httpx.MockTransport(handler)).create_charge(req)
    assert b"https://app.example.test/pago" in seen["body"]
    get_settings.cache_clear()


def test_payment_during_link_creation_keeps_push_and_drops_link(env):
    engine, pey = env
    send_pushes(engine, pey, age_s=escalera.EXPIRA_SEG + 5)
    push = cobros_of(engine, 1)[0]

    class PaidMidway(StatusPey):
        def create_charge(self, req):
            with Session(engine) as other:  # the customer pays the push while the link is created
                assert escalera.apply_payment(other, 1, Payment(push.pey_referencia, push.monto))
                other.commit()
            return super().create_charge(req)

    pey2 = PaidMidway()
    pey2.charges, pey2.forced = pey.charges, pey.forced
    with Session(engine) as s, pytest.raises(escalera.EscaleraRefused) as e:
        escalera.escalate(s, 1, 1, pey2, FakeWhatsApp())
    assert e.value.status == 409
    rows = cobros_of(engine, 1)
    assert [c.estado for c in rows] == ["PAGADO"] and rows[0].pey_referencia == push.pey_referencia


def test_replayed_payment_is_not_overpayment(env):
    engine, pey = env
    send_pushes(engine, pey, age_s=escalera.EXPIRA_SEG + 5)
    with Session(engine) as s:
        escalera.escalate(s, 1, 1, pey, FakeWhatsApp())
    old, new = cobros_of(engine, 1)
    for ref, amount in ((old.pey_referencia, old.monto), (new.pey_referencia, new.monto)):
        pay = Payment(ref, amount)
        with Session(engine) as s:
            assert escalera.apply_payment(s, 1, pay) or ref == new.pey_referencia
            s.commit()
    with Session(engine) as s:  # the real second payment (the link) is the only overpayment
        assert s.exec(select(db.MovimientoT).where(db.MovimientoT.tipo == "sobrepago")).all()
    for pay in (Payment(old.pey_referencia, old.monto), Payment(new.pey_referencia, new.monto)):
        for _ in range(2):  # webhook delivered again: nothing new is recorded
            with Session(engine) as s:
                escalera.apply_payment(s, 1, pay)
                s.commit()
    with Session(engine) as s:
        tipos = sorted(m.tipo for m in s.exec(select(db.MovimientoT)))
    assert tipos.count("sobrepago") == 1 and tipos.count("cobro_pagado") == 1


def test_replay_of_single_payment_records_nothing(env):
    engine, pey = env
    send_pushes(engine, pey, age_s=escalera.EXPIRA_SEG + 5)
    with Session(engine) as s:
        escalera.escalate(s, 1, 1, pey, FakeWhatsApp())
    _, new = cobros_of(engine, 1)
    for _ in range(3):
        with Session(engine) as s:
            escalera.apply_payment(s, 1, Payment(new.pey_referencia, new.monto))
            s.commit()
    with Session(engine) as s:
        assert [m.tipo for m in s.exec(select(db.MovimientoT))] == ["push_reemplazado_por_link", "cobro_pagado"]


def test_orphan_link_reference_is_kept_when_push_settles_mid_creation(env):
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
        tipos = [m.tipo for m in s.exec(select(db.MovimientoT).where(db.MovimientoT.cobro_id == push.id))]
    assert any(t.startswith("link_huerfano:") for t in tipos)
