from secrets import token_urlsafe
from typing import Literal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app import db
from app.config import get_settings
from app.main import app
from app.routers import pago_manual as pago_router
from app.services import ledger, realtime, staff_auth
from app.services.pago_manual import mark_paid
from app.services.pey.webhook import Payment
from app.services.staff_auth import Principal


@pytest.fixture
def session():
    engine = create_engine("sqlite://")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        session.add(db.NegocioT(id=1, nombre="Taquería", giro="taquería"))
        session.add(db.LugarT(id=1, negocio_id=1, nombre="Mesa", plano_x=0, plano_y=0))
        session.add(db.PersonalT(id=1, negocio_id=1, nombre="Operadora"))
        session.add(db.SesionT(id=1, lugar_id=1, estado="COBRANDO"))
        for person_id in (1, 2):
            session.add(db.ClienteT(id=person_id, telefono_e164=f"demo-{person_id}"))
            session.add(
                db.ParticipanteT(id=person_id, sesion_id=1, cliente_id=person_id)
            )
        session.commit()
        yield session
    engine.dispose()


def add_share(session: Session, person_id: int, *, paid: bool = False) -> int:
    session.add(
        db.CobroT(
            id=person_id,
            sesion_id=1,
            participante_id=person_id,
            monto=1500,
            propina=150,
            metodo="codi_push",
            estado="PAGADO" if paid else "CREADO",
            pey_referencia=f"demo-{person_id}" if paid else None,
            idempotency_key=f"share-{person_id}",
        )
    )
    session.commit()
    return person_id


def pay(
    session: Session,
    cobro_id: int,
    metodo: Literal["efectivo", "terminal"] = "efectivo",
):
    return mark_paid(session, cobro_id, metodo, negocio_id=1, personal_id=1)


def test_cash_marks_cobro_paid_and_audits(session):
    cobro_id = add_share(session, 1)
    subscription = realtime.subscribe("negocio:1")
    try:
        cobro = pay(session, cobro_id)
        event = subscription.queue.get_nowait()
    finally:
        subscription.close()

    assert cobro is not None
    assert event["tipo"] == "cobro_pagado"
    assert event["detalle"]["cobro_id"] == cobro.id
    assert (cobro.estado, cobro.metodo, cobro.creado_por_personal_id) == (
        "PAGADO",
        "efectivo",
        1,
    )
    assert cobro.pagado_en is not None
    move = session.exec(select(db.MovimientoT)).one()
    assert (move.cobro_id, move.tipo, move.monto, move.actor) == (
        cobro.id,
        "cobro_pagado",
        1650,
        "personal:1",
    )
    audit = session.exec(select(db.AuditoriaT)).one()
    assert (audit.negocio_id, audit.actor, audit.accion) == (
        1,
        "personal:1",
        "cobro_pagado",
    )
    assert audit.detalle["cobro_id"] == cobro.id
    assert audit.detalle["metodo"] == "efectivo"
    assert session.get(db.SesionT, 1).estado == "PARCIAL"


def test_already_paid_cobro_is_refused(session):
    cobro_id = add_share(session, 1, paid=True)

    with pytest.raises(ValueError, match="ya está pagado"):
        pay(session, cobro_id, "terminal")

    assert session.get(db.CobroT, cobro_id).metodo == "codi_push"
    assert session.exec(select(db.MovimientoT)).all() == []
    assert session.exec(select(db.AuditoriaT)).all() == []


def test_session_paid_when_last_share_is_cash(session):
    add_share(session, 1, paid=True)
    pay(session, add_share(session, 2))

    sesion = session.get(db.SesionT, 1)
    assert sesion.estado == "PAGADA"
    assert sesion.pagada_en is not None


def test_zero_balance_participant_does_not_keep_session_open(session):
    sesion = session.get(db.SesionT, 1)
    sesion.modo_division = "por_consumo"
    session.add(
        db.CargoT(
            sesion_id=1,
            producto_id=1,
            cantidad=1,
            precio_unitario_congelado=1500,
            asignado_a=[1],
        )
    )
    pay(session, add_share(session, 1))

    assert session.get(db.SesionT, 1).estado == "PAGADA"
    assert session.get(db.CobroT, 2) is None


def add_pey_cobro(session: Session, cobro_id: int, estado: str, person_id: int = 1):
    session.add(
        db.CobroT(
            id=cobro_id,
            sesion_id=1,
            participante_id=person_id,
            monto=1500,
            propina=150,
            metodo="codi_push",
            estado=estado,
            pey_referencia=f"pey-{cobro_id}",
            idempotency_key=f"share-{cobro_id}",
        )
    )
    session.commit()
    return cobro_id


def test_pending_pey_cobro_is_refused_and_pey_still_settles_it(session):
    add_pey_cobro(session, 1, "ENVIADO")

    with pytest.raises(ValueError, match="pey"):
        pay(session, 1)

    # the confirmation race: pey settles the request after the staff attempt
    events = ledger.apply_payment(session, 1, Payment("pey-1", 1650))
    session.commit()
    assert events is not None
    assert session.get(db.CobroT, 1).estado == "PAGADO"
    assert session.exec(select(db.CobroT)).all() == [session.get(db.CobroT, 1)]
    assert [m.actor for m in session.exec(select(db.MovimientoT))] == ["pey"]


def test_expired_pey_cobro_is_paid_in_cash_on_the_same_row(session):
    add_pey_cobro(session, 1, "EXPIRADO")

    cobro = pay(session, 1)

    assert (cobro.id, cobro.estado, cobro.metodo) == (1, "PAGADO", "efectivo")
    assert len(session.exec(select(db.CobroT)).all()) == 1
    audit = session.exec(select(db.AuditoriaT)).one()
    assert audit.detalle["estado_previo"] == "EXPIRADO"


def test_cash_after_expiry_then_last_share_by_pey_closes_session(session):
    add_pey_cobro(session, 1, "EXPIRADO", person_id=1)
    add_pey_cobro(session, 2, "ENVIADO", person_id=2)

    pay(session, 1)
    ledger.apply_payment(session, 1, Payment("pey-2", 1650))
    session.commit()

    assert session.get(db.SesionT, 1).estado == "PAGADA"


def test_last_share_by_pey_first_then_cash_after_expiry_closes_session(session):
    add_pey_cobro(session, 1, "EXPIRADO", person_id=1)
    add_pey_cobro(session, 2, "ENVIADO", person_id=2)

    ledger.apply_payment(session, 1, Payment("pey-2", 1650))
    session.commit()
    pay(session, 1)

    assert session.get(db.SesionT, 1).estado == "PAGADA"


def test_participant_with_other_active_cobro_is_refused(session):
    add_pey_cobro(session, 1, "EXPIRADO")
    add_pey_cobro(session, 2, "ENVIADO")  # a reissued QR for the same person

    with pytest.raises(ValueError, match="otro cobro activo"):
        pay(session, 1)

    assert session.get(db.CobroT, 2).estado == "ENVIADO"
    assert session.exec(select(db.MovimientoT)).all() == []


@pytest.fixture
def http():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        s.add(db.NegocioT(id=1, nombre="Taquería", giro="taquería"))
        s.add(db.LugarT(id=1, negocio_id=1, nombre="Mesa", plano_x=0, plano_y=0))
        s.add(db.PersonalT(id=1, negocio_id=1, nombre="Operadora"))
        s.add(db.SesionT(id=1, lugar_id=1, estado="COBRANDO"))
        s.add(db.ClienteT(id=1, telefono_e164="demo-1"))
        s.add(db.ParticipanteT(id=1, sesion_id=1, cliente_id=1))
        s.commit()
        add_share(s, 1)

    def override():
        with Session(engine) as s:
            yield s

    app.dependency_overrides[pago_router.get_session] = override
    app.dependency_overrides[pago_router.current_staff] = lambda: Principal(
        personal_id=1, negocio_id=1, rol="mesero"
    )
    yield engine
    app.dependency_overrides.clear()
    engine.dispose()


def test_marcar_pagado_endpoint_marks_cash_and_refuses_twice(http):
    client = TestClient(app)
    first = client.post("/cobros/1/marcar-pagado", json={"metodo": "efectivo"})
    again = client.post("/api/cobros/1/marcar-pagado", json={"metodo": "efectivo"})

    assert first.status_code == 200, first.text
    assert (first.json()["estado"], first.json()["metodo"]) == ("PAGADO", "efectivo")
    assert again.status_code == 409


def test_marcar_pagado_refuses_non_staff_and_other_business(http):
    app.dependency_overrides[pago_router.current_staff] = lambda: None
    anon = TestClient(app).post("/cobros/1/marcar-pagado", json={"metodo": "efectivo"})
    app.dependency_overrides[pago_router.current_staff] = lambda: Principal(
        personal_id=9, negocio_id=2, rol="dueño"
    )
    other = TestClient(app).post("/cobros/1/marcar-pagado", json={"metodo": "efectivo"})
    bad = TestClient(app).post("/cobros/1/marcar-pagado", json={"metodo": "bitcoin"})

    assert anon.status_code == 403
    assert other.status_code == 404
    assert bad.status_code == 422
    with Session(http) as s:
        assert s.get(db.CobroT, 1).estado == "CREADO"


def test_signed_staff_cookie_marks_paid_without_override(http, monkeypatch):
    del app.dependency_overrides[pago_router.current_staff]
    monkeypatch.setattr(get_settings(), "session_secret", token_urlsafe(32))
    cookie = staff_auth.sign_session(Principal(1, 1, "operador"))

    anon = TestClient(app).post("/cobros/1/marcar-pagado", json={"metodo": "efectivo"})
    r = TestClient(app, cookies={staff_auth.COOKIE: cookie}).post(
        "/cobros/1/marcar-pagado", json={"metodo": "efectivo"}
    )

    assert anon.status_code == 401
    assert r.status_code == 200, r.text
    assert r.json()["estado"] == "PAGADO"
