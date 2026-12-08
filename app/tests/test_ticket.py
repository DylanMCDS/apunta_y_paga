"""APY-018: GET /sesiones/{id}/ticket. Fake data only."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app import db
from app.main import app
from app.routers import webhooks


@pytest.fixture
def env():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        s.add(db.NegocioT(id=1, nombre="El Fogón", giro="taqueria"))
        s.add(db.LugarT(id=4, negocio_id=1, nombre="Mesa 4", plano_x=1, plano_y=1))
        s.add(db.ProductoT(id=1, negocio_id=1, nombre="Tacos al pastor", tipo="comida", precio_base=9500))
        s.add(db.ProductoT(id=2, negocio_id=1, nombre="Refresco", tipo="bebida", precio_base=2000))
        s.add(db.SesionT(id=1, lugar_id=4, estado="PAGADA"))
        s.add(db.SesionT(id=2, lugar_id=4, estado="COBRANDO"))
        s.add(db.SesionT(id=3, lugar_id=4, estado="PARCIAL"))
        s.add(db.ClienteT(id=1, telefono_e164="+5215500000001"))
        s.commit()
        for sid in (1, 2, 3):
            s.add(db.ParticipanteT(id=sid * 10 + 1, sesion_id=sid, cliente_id=1))
            s.add(db.CargoT(sesion_id=sid, producto_id=1, cantidad=2, precio_unitario_congelado=9000))
            s.add(db.CargoT(sesion_id=sid, producto_id=2, cantidad=1, precio_unitario_congelado=2000))
        s.commit()
        for cid, sid, estado, ref in ((1, 1, "PAGADO", "ref-1"), (2, 2, "ENVIADO", "ref-2"), (3, 3, "PAGADO", "ref-3")):
            s.add(
                db.CobroT(
                    id=cid, sesion_id=sid, participante_id=sid * 10 + 1, monto=20000,
                    propina=2000, metodo="codi_push", estado=estado,
                    pey_referencia=ref, idempotency_key=f"k{cid}",
                )
            )
        s.commit()

    def override():
        with Session(engine) as s:
            yield s

    app.dependency_overrides[webhooks.get_session] = override
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_ticket_lists_frozen_items_tip_and_reference(env):
    r = env.get("/sesiones/1/ticket")
    assert r.status_code == 200
    t = r.json()
    # frozen unit price 9000, not the current catalog price 9500
    assert [
        (l["nombre"], l["cantidad"], l["precio_unitario_cents"], l["subtotal_cents"])
        for l in t["lineas"]
    ] == [("Tacos al pastor", 2, 9000, 18000), ("Refresco", 1, 2000, 2000)]
    assert t["subtotal_cents"] == 20000
    assert t["propina_cents"] == 2000
    assert t["total_cents"] == 22000
    assert t["referencias"] == ["ref-1"]
    assert t["negocio"] == "El Fogón"


@pytest.mark.parametrize("sesion_id", [2, 3])
def test_ticket_refused_before_pagado(env, sesion_id):
    r = env.get(f"/sesiones/{sesion_id}/ticket")
    assert r.status_code == 403
    assert "referencias" not in r.json()


def test_ticket_also_served_under_api_prefix_for_the_web(env):
    assert env.get("/api/sesiones/1/ticket").json()["total_cents"] == 22000
    assert env.get("/api/sesiones/2/ticket").status_code == 403


def test_ticket_unknown_sesion_is_404(env):
    assert env.get("/sesiones/99/ticket").status_code == 404


@pytest.fixture
def mesa():
    """A paid table of two: subtotal 18400, each participant paid 10120 (tip 920 each): total 20240."""
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        s.add(db.NegocioT(id=1, nombre="El Fogón", giro="taqueria"))
        s.add(db.LugarT(id=4, negocio_id=1, nombre="Mesa 4", plano_x=1, plano_y=1))
        s.add(db.ProductoT(id=1, negocio_id=1, nombre="Tacos al pastor", tipo="comida", precio_base=9500))
        s.add(db.ProductoT(id=2, negocio_id=1, nombre="Refresco", tipo="bebida", precio_base=2000))
        s.add(db.SesionT(id=4, lugar_id=4, estado="PAGADA"))
        s.add(db.ClienteT(id=1, telefono_e164="+5215500000001"))
        s.add(db.ClienteT(id=2, telefono_e164="+5215500000002"))
        s.commit()
        s.add(db.ParticipanteT(id=41, sesion_id=4, cliente_id=1))
        s.add(db.ParticipanteT(id=42, sesion_id=4, cliente_id=2))
        s.add(db.CargoT(sesion_id=4, producto_id=1, cantidad=2, precio_unitario_congelado=9000))
        s.add(db.CargoT(sesion_id=4, producto_id=2, cantidad=1, precio_unitario_congelado=400))
        s.commit()
        for cid, part, ref in ((41, 41, "ref-41"), (42, 42, "ref-42")):
            s.add(
                db.CobroT(
                    id=cid, sesion_id=4, participante_id=part, monto=10120, propina=920,
                    metodo="codi_push", estado="PAGADO", pey_referencia=ref,
                    idempotency_key=f"k{cid}",
                )
            )
        s.commit()

    def override():
        with Session(engine) as s:
            yield s

    app.dependency_overrides[webhooks.get_session] = override
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_ticket_returns_paid_share_for_participant(mesa):
    t = mesa.get("/sesiones/4/ticket?participante_id=41").json()
    assert t["mi_parte"]["participante_id"] == 41
    assert t["mi_parte"]["monto_cents"] == 10120  # the cobro amount: $101.20
    assert t["total_cents"] == 20240  # the whole table: $202.40


def test_mi_cobro_returns_amount_before_pagado(env):
    r = env.get("/sesiones/2/mi-cobro?participante_id=21")
    assert r.status_code == 200
    assert r.json() == {
        "participante_id": 21,
        "estado": "ENVIADO",
        "metodo": "codi_push",
        "monto_cents": 20000,
        "propina_cents": 2000,
        "negocio": "El Fogón",
    }


def test_mi_cobro_push_only_has_no_links_to_fall_back_on(env):
    # The charge reply's qr/link are not stored (APY-015 request): the cobro carries no link to fall back on.
    body = env.get("/sesiones/2/mi-cobro?participante_id=21").json()
    assert body["metodo"] == "codi_push"
    assert body.get("qr_url") is None
    assert body.get("link_url") is None


def _set_metodo(env, metodo, ref):
    # the env fixture's engine lives behind the overridden session dependency
    gen = app.dependency_overrides[webhooks.get_session]()
    s = next(gen)
    c = s.get(db.CobroT, 2)
    c.metodo, c.pey_referencia = metodo, ref
    s.add(c)
    s.commit()
    gen.close()


def test_mi_cobro_returns_qr_payload_for_qr_cobro(env):
    from app.routers import cobros
    from app.services.pey.fake import FakePey
    from app.services.pey.port import ChargeRequest

    fake = FakePey()
    charge = fake.create_charge(ChargeRequest(idempotency_key="k2", amount_cents=20000, metodo="codi_qr"))
    _set_metodo(env, "codi_qr", charge.reference)
    app.dependency_overrides[cobros.get_pey] = lambda: fake
    body = env.get("/sesiones/2/mi-cobro?participante_id=21").json()
    assert body["metodo"] == "codi_qr"
    assert body["qr_url"] == charge.qr_url and body["qr_url"]
    assert body["link_url"] is None


def test_mi_cobro_qr_cobro_without_pey_answers_without_payload(env):
    from fastapi import HTTPException

    from app.routers import cobros

    def down():
        raise HTTPException(status_code=503, detail="pey no configurado")

    _set_metodo(env, "codi_qr", "ref-x")
    app.dependency_overrides[cobros.get_pey] = down
    r = env.get("/sesiones/2/mi-cobro?participante_id=21")
    assert r.status_code == 200
    assert r.json()["qr_url"] is None and r.json()["link_url"] is None
