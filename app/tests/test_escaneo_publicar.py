import base64

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, create_engine, select

from app import db
from app.main import app
from app.routers import escaneos
from app.routers.webhooks import get_session
from app.services import escaneo
from app.services.ai import FakeAI
from app.services.seed import seed_database
from app.services.staff_auth import Principal

JPEG = b"\xff\xd8\xff\xe0fake-jpeg"


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


def body(*names):
    return {"archivos": [{"nombre": n, "tipo": "image/jpeg", "contenido_b64": b64(JPEG)} for n in names]}


def scan(secciones=(), combos=(), dudas=()):
    return {"secciones": list(secciones), "combos": list(combos), "dudas": list(dudas)}


def prod(nombre, precio=5000, **extra):
    return {"nombre": nombre, "precio_cents": precio, **extra}


@pytest.fixture
def api(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'publicar.db'}")
    db.init_db(engine)
    seed_database(engine)
    with Session(engine) as s:
        negocio_id = s.exec(select(db.NegocioT)).first().id
    monkeypatch.setattr(escaneo.service, "STORAGE", tmp_path / "tmp-escaneos")
    state = {"rol": "dueño", "fake": FakeAI()}

    def session():
        with Session(engine) as s:
            yield s

    def principal():
        return Principal(personal_id=1, negocio_id=negocio_id, rol=state["rol"])

    app.dependency_overrides[get_session] = session
    app.dependency_overrides[escaneos.Manager.dependency] = principal
    app.dependency_overrides[escaneos.get_ai_port] = lambda: state["fake"]
    try:
        yield TestClient(app), engine, state, negocio_id
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def escanear(api, response):
    client, _, state, _ = api
    state["fake"] = FakeAI({escaneo.PROMPT: response})
    r = client.post("/menu/escaneos", json=body("menu1.jpg"))
    assert r.status_code == 201, r.text
    return r.json()["id"]


LIMPIO = scan(
    secciones=[
        {
            "nombre": "Tacos",
            "productos": [
                prod(
                    "Taco de canasta",
                    3500,
                    variantes=[{"nombre": "Orden", "precio_cents": 9000}],
                    modificadores=[{"nombre": "Extra piña", "precio_extra_cents": 1000}],
                    horario_desde="08:00",
                    horario_hasta="12:00",
                )
            ],
        }
    ]
)


def test_publish_refused_with_open_doubts(api):
    client, engine, _state, _ = api
    with Session(engine) as s:
        antes = len(s.exec(select(db.ProductoT)).all())
    eid = escanear(api, scan(secciones=[{"nombre": "Tacos", "productos": [prod("Gringa", None)]}]))
    r = client.post(f"/menu/escaneos/{eid}/publicar")
    assert r.status_code == 409, r.text
    assert "dudas" in r.json()["detail"].lower()
    with Session(engine) as s:
        assert s.get(escaneo.EscaneoT, eid).estado == "EN_REVISION"
        assert len(s.exec(select(db.ProductoT)).all()) == antes


def test_publish_creates_catalog_with_aliases(api):
    client, engine, _state, negocio_id = api
    eid = escanear(api, LIMPIO)
    r = client.post(f"/menu/escaneos/{eid}/publicar")
    assert r.status_code == 200, r.text
    assert r.json()["estado"] == "PUBLICADO"
    with Session(engine) as s:
        assert s.get(escaneo.EscaneoT, eid).estado == "PUBLICADO"
        seccion = s.exec(select(db.SeccionMenuT).where(db.SeccionMenuT.negocio_id == negocio_id)).all()
        assert [x.nombre for x in seccion] == ["Tacos"]
        producto = s.exec(select(db.ProductoT).where(db.ProductoT.nombre == "Taco de canasta")).one()
        assert producto.precio_base == 3500 and producto.activo is True
        assert producto.seccion_id == seccion[0].id
        assert "taco de canasta" in producto.alias
        assert producto.horario_desde == "08:00" and producto.horario_hasta == "12:00"
        variante = s.exec(select(db.VarianteT).where(db.VarianteT.producto_id == producto.id)).one()
        assert variante.nombre == "Orden" and variante.precio_cents == 9000
        mod = s.exec(select(db.ModificadorT).where(db.ModificadorT.producto_id == producto.id)).one()
        assert mod.nombre == "Extra piña" and mod.precio_extra_cents == 1000
        audit = s.exec(select(db.AuditoriaT).where(db.AuditoriaT.accion == "menu.escaneo.publicado")).all()
        assert len(audit) == 1 and audit[0].detalle["escaneo_id"] == eid


def test_discard_marks_descartado(api):
    client, engine, _state, _ = api
    with Session(engine) as s:
        antes = len(s.exec(select(db.ProductoT)).all())
    eid = escanear(api, LIMPIO)
    r = client.post(f"/menu/escaneos/{eid}/descartar")
    assert r.status_code == 200, r.text
    assert r.json()["estado"] == "DESCARTADO"
    with Session(engine) as s:
        assert s.get(escaneo.EscaneoT, eid).estado == "DESCARTADO"
        assert len(s.exec(select(db.ProductoT)).all()) == antes


def test_publication_can_be_reverted(api):
    client, engine, _state, negocio_id = api
    eid = escanear(api, LIMPIO)
    assert client.post(f"/menu/escaneos/{eid}/publicar").status_code == 200
    r = client.post(f"/menu/escaneos/{eid}/revertir")
    assert r.status_code == 200, r.text
    assert r.json()["estado"] == "REVERTIDO"
    with Session(engine) as s:
        producto = s.exec(select(db.ProductoT).where(db.ProductoT.nombre == "Taco de canasta")).one()
        assert producto.activo is False
        assert s.get(escaneo.EscaneoT, eid).estado == "REVERTIDO"
        accion = [a.accion for a in s.exec(select(db.AuditoriaT).where(db.AuditoriaT.negocio_id == negocio_id)).all()]
        assert "menu.escaneo.revertido" in accion
