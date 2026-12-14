"""APY-039: split modes "Yo pago todo" (uno_paga) and "Monto libre". Fake data only (demo_data)."""

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app import db
from app.main import app
from app.routers import cuenta
from app.services.money import split_libre


@pytest.fixture
def env():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        s.add(db.NegocioT(id=1, nombre="El Fogón", giro="taqueria"))
        s.add(db.LugarT(id=4, negocio_id=1, nombre="Mesa 4", plano_x=1, plano_y=1))
        s.add(db.SesionT(id=1, lugar_id=4, estado="ABIERTA", abierta_en=datetime.now(UTC)))
        s.add(db.ProductoT(id=1, negocio_id=1, nombre="Taco", tipo="plato", precio_base=9200))
        for i, tel in ((1, "+5215500000001"), (2, "+5215500000002"), (3, "+5215500000003")):
            s.add(db.ClienteT(id=i, telefono_e164=tel, verificado_en=datetime.now(UTC)))
        s.commit()
        for i in (1, 2, 3):
            s.add(db.ParticipanteT(id=i, sesion_id=1, cliente_id=i))
        s.add(db.CargoT(sesion_id=1, producto_id=1, cantidad=2, precio_unitario_congelado=9200))
        s.commit()

    def override():
        with Session(engine) as s:
            yield s

    app.dependency_overrides[cuenta.get_session] = override
    yield engine
    app.dependency_overrides.clear()


def pedir(body):
    return TestClient(app).post("/sesiones/1/pedir-cuenta", json=body)


# total 18400 + 10% tip = 20240


def test_uno_paga_charges_total_to_payer(env):
    r = pedir({"propina_pct": 10, "modo": "uno_paga", "pagador_id": 2})
    assert r.status_code == 200
    assert r.json()["partes"] == {"1": 0, "2": 20240, "3": 0}
    assert r.json()["propina"] == 1840


def test_uno_paga_needs_a_participant_of_the_table(env):
    assert pedir({"modo": "uno_paga"}).status_code == 422
    assert pedir({"modo": "uno_paga", "pagador_id": 99}).status_code == 422


def test_monto_libre_remainder_goes_to_host(env):
    # participant 1 is the host (first at the table): 20240 - 5000 - 3000 = 12240
    r = pedir({"propina_pct": 10, "modo": "monto_libre", "montos": {"2": 5000, "3": 3000}})
    assert r.status_code == 200
    assert r.json()["partes"] == {"1": 12240, "2": 5000, "3": 3000}
    assert sum(r.json()["partes"].values()) == 20240


def test_monto_libre_refuses_ids_outside_the_table(env):
    r = pedir({"propina_pct": 10, "modo": "monto_libre", "montos": {"2": 5000, "99": 30000}})
    assert r.status_code == 422
    c = TestClient(app)
    assert c.get("/sesiones/1/cuenta?propina_pct=10&modo=monto_libre&montos=2:5000,99:30000").status_code == 422


def test_monto_libre_over_total_is_refused(env):
    r = pedir({"propina_pct": 10, "modo": "monto_libre", "montos": {"2": 15000, "3": 6000}})
    assert r.status_code == 422
    with Session(env) as s:
        assert s.get(db.SesionT, 1).estado == "ABIERTA"  # refused: the session did not move


def test_preview_accepts_the_new_modes(env):
    c = TestClient(app)
    r = c.get("/sesiones/1/cuenta?propina_pct=10&modo=uno_paga&pagador_id=3")
    assert r.json()["partes"] == {"1": 0, "2": 0, "3": 20240}
    r = c.get("/sesiones/1/cuenta?propina_pct=10&modo=monto_libre&montos=2:5000,3:3000")
    assert r.json()["partes"] == {"1": 12240, "2": 5000, "3": 3000}
    assert c.get("/sesiones/1/cuenta?modo=monto_libre&montos=2:99999").status_code == 422


def test_split_libre_cents_always_sum_to_total_plus_tip():
    out = split_libre(18401, 15, ["a", "b", "c"], "a", {"b": 1234, "c": 1})
    assert sum(out.values()) == 18401 + (18401 * 15 + 50) // 100
    with pytest.raises(ValueError):
        split_libre(1000, 0, ["a", "b"], "a", {"b": 1001})
    with pytest.raises(ValueError):
        split_libre(1000, 0, ["a", "b"], "a", {"b": -1})
