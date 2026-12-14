import base64
from pathlib import Path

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
    engine = create_engine(f"sqlite:///{tmp_path / 'escaneo.db'}")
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


def run(api, response, names=("menu1.jpg",)):
    client, _, state, _ = api
    state["fake"] = FakeAI({escaneo.PROMPT: response})
    return client.post("/menu/escaneos", json=body(*names))


def test_scan_produces_draft_in_revision(api):
    client, engine, state, negocio_id = api
    r = run(
        api,
        scan(
            secciones=[{"nombre": "Tacos", "productos": [prod("Taco al pastor", 3500, variantes=[{"nombre": "Orden", "precio_cents": 9000}])]}],
            combos=[{"nombre": "Combo pastor", "precio_cents": 12000, "incluye": ["Taco al pastor"]}],
        ),
    )
    assert r.status_code == 201
    data = r.json()
    assert data["estado"] == "EN_REVISION"
    assert data["borrador"]["secciones"][0]["productos"][0]["nombre"] == "Taco al pastor"
    assert data["borrador"]["combos"][0]["nombre"] == "Combo pastor"
    with Session(engine) as s:
        row = s.get(escaneo.EscaneoT, data["id"])
        assert row.estado == "EN_REVISION" and row.negocio_id == negocio_id
    assert client.get(f"/menu/escaneos/{data['id']}").json()["estado"] == "EN_REVISION"
    stored = list(Path(escaneo.service.STORAGE, str(data["id"])).iterdir())
    assert len(stored) == 1
    escaneo.descartar_archivos(data["id"])
    assert not Path(escaneo.service.STORAGE, str(data["id"])).exists()


def test_scan_rejects_bad_input_and_non_managers(api):
    client, _, state, _ = api
    bad = {"archivos": [{"nombre": "x.exe", "tipo": "application/x-msdownload", "contenido_b64": b64(b"MZ")}]}
    assert client.post("/menu/escaneos", json=bad).status_code == 422
    assert client.post("/menu/escaneos", json={"archivos": []}).status_code == 422
    big = {"archivos": [{"nombre": "a.jpg", "tipo": "image/jpeg", "contenido_b64": b64(b"0" * (escaneo.service.MAX_BYTES + 1))}]}
    assert client.post("/menu/escaneos", json=big).status_code == 413
    # the real role gate (no override) refuses an anonymous caller
    app.dependency_overrides.pop(escaneos.Manager.dependency)
    assert client.post("/menu/escaneos", json=body("a.jpg")).status_code == 401


def test_illegible_price_becomes_duda(api):
    r = run(
        api,
        scan(
            secciones=[
                {
                    "nombre": "Bebidas",
                    "productos": [
                        prod("Agua de horchata", None, precio_texto="$1?5", pagina=2, region="abajo-izquierda"),
                        prod("Refresco", 99999999),
                        prod("Cerveza", 4500),
                    ],
                }
            ]
        ),
    )
    dudas = r.json()["dudas"]
    horchata = [d for d in dudas if d["producto"] == "Agua de horchata"]
    assert horchata and horchata[0]["pagina"] == 2 and horchata[0]["region"] == "abajo-izquierda"
    assert "precio" in horchata[0]["motivo"].lower()
    assert any(d["producto"] == "Refresco" and "rango" in d["motivo"].lower() for d in dudas)
    assert not any(d["producto"] == "Cerveza" for d in dudas)


def test_duplicate_names_are_flagged(api):
    r = run(
        api,
        scan(
            secciones=[
                {"nombre": "Tacos", "productos": [prod("Taco al Pastor"), prod("taco al pastor ")]},
                {"nombre": "Postres", "productos": []},
                {"nombre": "Platos", "productos": [prod("Arrachera", None, variantes=[{"nombre": "Chica"}])]},
            ]
        ),
    )
    motivos = [d["motivo"].lower() for d in r.json()["dudas"]]
    assert any("duplicado" in m for m in motivos)
    assert any("sección vacía" in m for m in motivos)
    assert any("variante" in m for m in motivos)


def test_allergens_are_never_inferred(api):
    r = run(
        api,
        scan(secciones=[{"nombre": "Entradas", "productos": [prod("Queso fundido", 8900, alergenos=["lácteo", "gluten"])]}]),
    )
    data = r.json()
    p = data["borrador"]["secciones"][0]["productos"][0]
    assert "alergenos" not in p and "alergenos_declarados" not in p
    sug = p["sugerencias"]
    assert sug["tipo"]["estado"] == "por_confirmar" and sug["tipo"]["valor"]
    assert sug["alias"]["estado"] == "por_confirmar"
    assert sug["etiquetas"]["estado"] == "por_confirmar"
    assert not any("alerg" in k for k in sug)
    assert "lácteo" not in str(data["borrador"]) and "gluten" not in str(data["borrador"])
