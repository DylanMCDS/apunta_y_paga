"""APY-098: services per professional, commission % per professional, direct tip attribution and
GET /reportes/comisiones. Money is integer cents; the local day is America/Mexico_City. Fake data only (demo_data).

Rules (chosen here):
- Tip received by a cobro = what the ledger says beyond its bill: sum(movimiento cobro_pagado) - cobro.monto,
  never below 0. cobro.propina alone is not trusted and propina_pct is never applied to unpaid money.
- A session counts on the local day of its last PAGADO cobro, once the session is PAGADA.
- Commission: each non-cancelled service tagged to a professional earns floor(value * porcentaje / 100),
  value = cantidad * precio_unitario_congelado, summed per professional.
- A tip is split among the professionals of its session by their services' value (integer cents, the
  remainder goes to the lowest personal id); a session without tagged services gives "sin asignar".
"""

import itertools
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app import db
from app.config import get_settings
from app.main import app
from app.routers import profesionales as router
from app.services import profesionales as service
from app.services.staff_auth import Principal

LOCAL = ZoneInfo("America/Mexico_City")
DIA = "2026-12-14"
_IDS = itertools.count(1)


def local(day: int, hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 12, day, hour, minute, tzinfo=LOCAL).astimezone(UTC)


@pytest.fixture
def engine():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        s.add(db.NegocioT(id=1, nombre="Barbería Uno", giro="barbería"))
        s.add(db.NegocioT(id=2, nombre="Barbería Dos", giro="barbería"))
        s.add(db.LugarT(id=1, negocio_id=1, nombre="Silla 1", plano_x=0, plano_y=0))
        s.add(db.PersonalT(id=1, negocio_id=1, nombre="Ana", rol="operador"))
        s.add(db.PersonalT(id=2, negocio_id=1, nombre="Beto", rol="operador"))
        s.add(db.PersonalT(id=3, negocio_id=2, nombre="Otra", rol="operador"))
        s.add(db.PersonalT(id=4, negocio_id=1, nombre="Dueña", rol="dueño"))
        s.add(db.ProductoT(id=1, negocio_id=1, nombre="Corte", tipo="servicio", precio_base=15000))
        s.add(db.ClienteT(id=1, telefono_e164="demo-1"))
        s.commit()
    yield engine
    engine.dispose()


@pytest.fixture
def client(engine):
    def override():
        with Session(engine) as s:
            yield s

    app.dependency_overrides[router.get_session] = override
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def como(personal_id: int, negocio_id: int, rol: str = "operador") -> None:
    app.dependency_overrides[router.current_staff] = lambda: Principal(personal_id, negocio_id, rol)


def sesion(engine, estado: str = "PAGADA") -> int:
    with Session(engine) as s:
        x = db.SesionT(lugar_id=1, estado=estado)
        s.add(x)
        s.commit()
        return x.id


def servicio(engine, sesion_id: int, *, precio: int = 15000, cantidad: int = 1, cancelado: bool = False,
             personal_id: int | None = None) -> int:
    with Session(engine) as s:
        c = db.CargoT(
            sesion_id=sesion_id, producto_id=1, cantidad=cantidad, precio_unitario_congelado=precio,
            cancelado_en=local(14, 9) if cancelado else None,
        )
        s.add(c)
        s.commit()
        if personal_id is not None:
            s.add(service.CargoProfesionalT(cargo_id=c.id, personal_id=personal_id, negocio_id=1))
            s.commit()
        return c.id


def cobro(engine, sesion_id: int, *, monto: int, pagado_en: datetime, propina: int = 0,
          cobrado: int | None = None) -> int:
    """A PAGADO cobro and its cobro_pagado movimiento (the ledger). `cobrado` defaults to monto + propina."""
    with Session(engine) as s:
        p = db.ParticipanteT(sesion_id=sesion_id, cliente_id=1)
        s.add(p)
        s.commit()
        c = db.CobroT(
            sesion_id=sesion_id, participante_id=p.id, monto=monto, propina=propina, metodo="efectivo",
            estado="PAGADO", pagado_en=pagado_en, idempotency_key=f"apy098-{next(_IDS)}",
        )
        s.add(c)
        s.commit()
        s.add(db.MovimientoT(cobro_id=c.id, tipo="cobro_pagado",
                             monto=monto + propina if cobrado is None else cobrado, actor="personal:1"))
        s.commit()
        return c.id


def reporte(client, fecha: str = DIA, negocio: int = 1):
    return client.get("/reportes/comisiones", params={"negocio_id": negocio, "fecha": fecha})


def fila(rep: dict, personal_id: int) -> dict:
    """The professional's row, or zeros when the report has none for them."""
    found = next((f for f in rep["profesionales"] if f["personal_id"] == personal_id), None)
    return found or {"base_cents": 0, "comision_cents": 0, "propina_cents": 0}


def tagged(engine, cargo_id: int) -> int | None:
    with Session(engine) as s:
        link = s.get(service.CargoProfesionalT, cargo_id)
        return link.personal_id if link else None


def porcentaje(engine, personal_id: int) -> int | None:
    with Session(engine) as s:
        row = s.get(service.ComisionT, personal_id)
        return row.porcentaje if row else None


def test_cargo_records_professional(engine, client):
    c = servicio(engine, sesion(engine))
    como(2, 1)
    res = client.post(f"/cargos/{c}/profesional", json={"personal_id": 1})
    assert res.status_code == 200
    assert tagged(engine, c) == 1


def test_commission_computed_per_professional(engine, client):
    como(4, 1, "dueño")
    assert client.put("/negocio/profesionales/1/comision", json={"porcentaje": 40}).status_code == 200
    assert client.put("/negocio/profesionales/2/comision", json={"porcentaje": 35}).status_code == 200
    s = sesion(engine)
    servicio(engine, s, precio=15000, personal_id=1)
    servicio(engine, s, precio=10001, personal_id=2)
    cobro(engine, s, monto=25001, pagado_en=local(14, 10))
    como(2, 1)
    rep = reporte(client).json()
    # floor(15000 * 40 / 100) = 6000; floor(10001 * 35 / 100) = 3500
    assert fila(rep, 1)["base_cents"] == 15000
    assert fila(rep, 1)["comision_cents"] == 6000
    assert fila(rep, 2)["comision_cents"] == 3500


def test_tip_goes_to_professional(engine, client):
    s = sesion(engine)
    servicio(engine, s, precio=15000, personal_id=1)
    servicio(engine, s, precio=5000, personal_id=2)
    cobro(engine, s, monto=20000, propina=2000, pagado_en=local(14, 10))
    como(2, 1)
    rep = reporte(client).json()
    # the tip is split by the services' value: 2000 * 15000 / 20000 = 1500 and 500
    assert fila(rep, 1)["propina_cents"] == 1500
    assert fila(rep, 2)["propina_cents"] == 500
    assert rep["propinas_sin_asignar_cents"] == 0


def test_tip_without_professional_is_sin_asignar(engine, client):
    s = sesion(engine)
    servicio(engine, s, precio=8000)
    cobro(engine, s, monto=8000, propina=800, pagado_en=local(14, 10))
    como(2, 1)
    rep = reporte(client).json()
    assert rep["propinas_sin_asignar_cents"] == 800
    assert all(f["propina_cents"] == 0 for f in rep["profesionales"])


def test_tip_is_what_the_ledger_received(engine, client):
    s = sesion(engine)
    servicio(engine, s, precio=10000, personal_id=1)
    # the cobro says propina 1000 but the ledger only received the bill (cash without tip)
    cobro(engine, s, monto=10000, propina=1000, cobrado=10000, pagado_en=local(14, 10))
    como(2, 1)
    rep = reporte(client).json()
    assert fila(rep, 1)["base_cents"] == 10000  # the service is seen, so the zero tip is a real answer
    assert fila(rep, 1)["propina_cents"] == 0


def test_tip_remainder_goes_to_first_professional(engine, client):
    s = sesion(engine)
    servicio(engine, s, precio=10000, personal_id=1)
    servicio(engine, s, precio=10000, personal_id=2)
    cobro(engine, s, monto=20000, propina=1001, pagado_en=local(14, 10))
    como(2, 1)
    rep = reporte(client).json()
    assert fila(rep, 1)["propina_cents"] == 501
    assert fila(rep, 2)["propina_cents"] == 500


def test_professional_of_other_business_is_refused(engine, client):
    c = servicio(engine, sesion(engine))
    como(1, 1)
    res = client.post(f"/cargos/{c}/profesional", json={"personal_id": 3})  # personal 3 is of negocio 2
    assert res.status_code == 400
    assert tagged(engine, c) is None


def test_cargo_of_other_business_cannot_be_tagged(engine, client):
    c = servicio(engine, sesion(engine))  # negocio 1
    como(3, 2)
    res = client.post(f"/cargos/{c}/profesional", json={"personal_id": 3})
    assert res.status_code == 403
    assert tagged(engine, c) is None


def test_commission_pct_is_validated_0_to_100(engine, client):
    como(4, 1, "dueño")
    for bad in (101, -1):
        assert client.put("/negocio/profesionales/1/comision", json={"porcentaje": bad}).status_code == 422
    assert porcentaje(engine, 1) is None
    assert client.put("/negocio/profesionales/1/comision", json={"porcentaje": 0}).status_code == 200
    assert client.put("/negocio/profesionales/2/comision", json={"porcentaje": 100}).status_code == 200
    assert porcentaje(engine, 1) == 0
    assert porcentaje(engine, 2) == 100


def test_cancelled_cargo_earns_no_commission(engine, client):
    como(4, 1, "dueño")
    client.put("/negocio/profesionales/1/comision", json={"porcentaje": 40})
    s = sesion(engine)
    servicio(engine, s, precio=15000, personal_id=1, cancelado=True)
    servicio(engine, s, precio=5000, personal_id=1)
    cobro(engine, s, monto=5000, pagado_en=local(14, 10))
    como(2, 1)
    # only the 5000 service counts: floor(5000 * 40 / 100) = 2000
    assert fila(reporte(client).json(), 1)["comision_cents"] == 2000


def test_report_covers_only_the_requested_local_day(engine, client):
    with Session(engine) as ss:
        ss.add(service.ComisionT(personal_id=1, negocio_id=1, porcentaje=10))
        ss.commit()
    antes = sesion(engine)  # paid 13 Dec 23:30 local: another day
    servicio(engine, antes, precio=10000, personal_id=1)
    cobro(engine, antes, monto=10000, propina=1000, pagado_en=local(13, 23, 30))
    hoy = sesion(engine)  # paid 14 Dec 00:30 local: this day
    servicio(engine, hoy, precio=10000, personal_id=1)
    cobro(engine, hoy, monto=10000, propina=500, pagado_en=local(14, 0, 30))
    como(2, 1)
    rep = reporte(client).json()
    assert fila(rep, 1)["base_cents"] == 10000
    assert fila(rep, 1)["propina_cents"] == 500
    assert fila(rep, 1)["comision_cents"] == 1000


def test_report_only_covers_callers_business(engine, client):
    como(3, 2, "dueño")
    assert reporte(client, negocio=1).status_code == 403
    res = reporte(client, negocio=2)
    assert res.status_code == 200
    assert res.json()["profesionales"] == []


def test_only_managers_set_commission(engine, client):
    como(2, 1, "operador")
    assert client.put("/negocio/profesionales/1/comision", json={"porcentaje": 40}).status_code == 403
    assert porcentaje(engine, 1) is None
    como(4, 1, "dueño")
    assert client.put("/negocio/profesionales/1/comision", json={"porcentaje": 40}).status_code == 200
    assert porcentaje(engine, 1) == 40


def test_staff_auth_refuses_anonymous(engine, client, monkeypatch):
    monkeypatch.setattr(get_settings(), "staff_auth", True)
    c = servicio(engine, sesion(engine))
    assert reporte(client).status_code == 401
    assert client.put("/negocio/profesionales/1/comision", json={"porcentaje": 40}).status_code == 401
    assert client.post(f"/cargos/{c}/profesional", json={"personal_id": 1}).status_code == 401
