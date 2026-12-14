from secrets import token_urlsafe

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, create_engine, select

from app import db
from app.main import app
from app.config import get_settings
from app.routers.correcciones import get_session
from app.services import staff_auth
from app.services.seed import seed_database


@pytest.fixture
def ctx(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'correcciones.db'}")
    db.init_db(engine)
    seed_database(engine)
    with Session(engine) as session:
        negocio = session.exec(select(db.NegocioT)).first()
        mesa = session.exec(select(db.LugarT).where(db.LugarT.nombre == "Mesa 4")).one()
        cuenta = db.SesionT(lugar_id=mesa.id)
        personal = db.PersonalT(negocio_id=negocio.id, nombre="Mesero demo")
        session.add_all([cuenta, personal])
        session.commit()
        producto = session.exec(select(db.ProductoT)).first()
        pastor = db.CargoT(
            sesion_id=cuenta.id, producto_id=producto.id, cantidad=3, precio_unitario_congelado=1000
        )
        otro = db.CargoT(
            sesion_id=cuenta.id, producto_id=producto.id, cantidad=1, precio_unitario_congelado=500
        )
        session.add_all([pastor, otro])
        session.commit()
        ids = {
            "sesion": cuenta.id,
            "personal": personal.id,
            "negocio": negocio.id,
            "pastor": pastor.id,
            "otro": otro.id,
        }

    def override():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = override
    monkeypatch.setattr(get_settings(), "session_secret", token_urlsafe(32))
    cookie = staff_auth.sign_session(
        staff_auth.Principal(ids["personal"], ids["negocio"], "operador")
    )
    ids["cookie"] = cookie
    try:
        yield TestClient(app, cookies={staff_auth.COOKIE: cookie}), engine, ids
    finally:
        del app.dependency_overrides[get_session]
        engine.dispose()


def staff(ids):
    return {}


def test_cancel_cargo_removes_it_from_total(ctx):
    client, engine, ids = ctx
    r = client.post(
        f"/cargos/{ids['pastor']}/cancelar",
        json={"cantidad": 3, "motivo": "se equivocó el mesero"},
        headers=staff(ids),
    )
    assert r.status_code == 200
    assert r.json()["total_cents"] == 500
    with Session(engine) as session:
        cargo = session.get(db.CargoT, ids["pastor"])
        assert cargo.cancelado_en is not None
        assert cargo.motivo_cancelacion == "se equivocó el mesero"


def test_partial_cancel_reduces_quantity(ctx):
    client, engine, ids = ctx
    r = client.post(
        f"/cargos/{ids['pastor']}/cancelar",
        json={"cantidad": 1, "motivo": "cancela un pastor"},
        headers=staff(ids),
    )
    assert r.status_code == 200
    assert r.json()["total_cents"] == 2 * 1000 + 500
    with Session(engine) as session:
        cargo = session.get(db.CargoT, ids["pastor"])
        assert cargo.cantidad == 2
        assert cargo.cancelado_en is None


def test_cancel_is_audited_with_staff(ctx):
    client, engine, ids = ctx
    client.post(
        f"/cargos/{ids['pastor']}/cancelar",
        json={"cantidad": 1, "motivo": "cancela un pastor"},
        headers=staff(ids),
    )
    with Session(engine) as session:
        filas = session.exec(select(db.AuditoriaT)).all()
    fila = next(f for f in filas if f.accion == "cargo.cancelado")
    assert fila.actor == "Mesero demo"
    assert fila.detalle["cargo_id"] == ids["pastor"]
    assert fila.detalle["motivo"] == "cancela un pastor"


def test_cancel_refused_while_cobrando(ctx):
    client, engine, ids = ctx
    with Session(engine) as session:
        cuenta = session.get(db.SesionT, ids["sesion"])
        cuenta.estado = "COBRANDO"
        session.add(cuenta)
        session.commit()
    r = client.post(
        f"/cargos/{ids['pastor']}/cancelar",
        json={"cantidad": 1, "motivo": "tarde"},
        headers=staff(ids),
    )
    assert r.status_code == 409
    with Session(engine) as session:
        assert session.get(db.CargoT, ids["pastor"]).cantidad == 3


def test_cancel_requires_staff_session(ctx):
    _, engine, ids = ctx
    anon = TestClient(app)
    for path in (f"/cargos/{ids['pastor']}/cancelar", f"/api/cargos/{ids['pastor']}/cancelar"):
        r = anon.post(path, json={"cantidad": 1, "motivo": "x"}, headers={"X-Personal-Id": "1"})
        assert r.status_code == 401
    with Session(engine) as session:
        assert session.get(db.CargoT, ids["pastor"]).cantidad == 3


def test_cancel_allowed_after_cuenta_pedida(ctx):
    client, engine, ids = ctx
    with Session(engine) as session:
        cuenta = session.get(db.SesionT, ids["sesion"])
        cuenta.estado = "CUENTA_PEDIDA"
        session.add(cuenta)
        session.commit()
    r = client.post(
        f"/cargos/{ids['pastor']}/cancelar", json={"cantidad": 1, "motivo": "antes de cobrar"}
    )
    assert r.status_code == 200


def test_cancelled_cargo_excluded_from_billing_total(ctx):
    client, engine, ids = ctx
    from app.services import cuenta

    r = client.post(f"/cargos/{ids['pastor']}/cancelar", json={"cantidad": 3, "motivo": "error"})
    assert r.status_code == 200
    with Session(engine) as session:
        assert cuenta.previa(session, ids["sesion"], 0)["total"] == 500


def test_cancel_path_is_staff_gated():
    assert staff_auth.is_staff_path("/api/cargos/7/cancelar")
