import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, create_engine, select

from app import db
from app.config import get_settings
from app.main import app
from app.routers.staff_auth import get_session
from app.services import staff_auth
from app.services.giros import plantilla_giro
from app.services.negocios import TelefonoOcupado, crear_negocio
from app.services.staff_auth import verify_pin


@pytest.mark.parametrize(
    ('giro', 'lugar'),
    [
        ('restaurante', 'Mesa'),
        ('bar', 'Mesa'),
        ('barbería', 'Silla'),
        ('taller', 'Bahía'),
        ('hotel', 'Camastro'),
        ('consultorio', 'Consultorio'),
        ('mostrador', None),
        ('eventos', 'Stand'),
    ],
)
def test_giro_template_sets_place_noun(giro, lugar):
    plantilla = plantilla_giro(giro)
    assert plantilla is not None
    assert plantilla.lugar == lugar


def test_consultorio_charges_last_patient():
    consultorio = plantilla_giro('consultorio')
    restaurante = plantilla_giro('restaurante')
    assert consultorio is not None
    assert restaurante is not None
    assert consultorio.cobrar_al_ultimo_paciente is True
    assert restaurante.cobrar_al_ultimo_paciente is False


def test_create_business_creates_owner():
    engine = create_engine("sqlite://")
    db.init_db(engine)
    telefono = f"000{1:07d}"
    pin = "1" * 4
    registro = {
        "nombre": "Café de prueba",
        "giro": "restaurante",
        "nombre_dueno": "Dueña de prueba",
        "telefono": telefono,
        "pin": pin,
    }
    with Session(engine) as session:
        negocio_id = crear_negocio(session, **registro)
        assert negocio_id is not None
        with pytest.raises(TelefonoOcupado):
            crear_negocio(session, **registro)

    with Session(engine) as session:
        negocio, = session.exec(select(db.NegocioT)).all()
        dueno, = session.exec(select(db.PersonalT)).all()
        assert negocio.id == dueno.negocio_id == negocio_id
        assert negocio.config_json["propina_sugerida"] == 10
        assert dueno.nombre == registro["nombre_dueno"]
        assert dueno.telefono == telefono
        assert dueno.activo is True
        assert dueno.rol == "dueño"
        assert dueno.pin_hash != pin
        assert verify_pin(pin, dueno.pin_hash)


@pytest.fixture
def preferencias_client(monkeypatch):
    monkeypatch.setenv("SESSION_SECRET", "test-secret-not-real")
    monkeypatch.setenv("STAFF_AUTH", "0")
    get_settings.cache_clear()
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    db.init_db(engine)
    with Session(engine) as session:
        session.add_all([
            db.NegocioT(id=1, nombre="Otro negocio", giro="bar"),
            db.NegocioT(
                id=2,
                nombre="Negocio propio",
                giro="consultorio",
                config_json={"ajeno_a_preferencias": True, "alertas": {"sin_actividad_min": 25}},
            ),
        ])
        session.commit()

    def override_session():
        with Session(engine) as session:
            yield session

    monkeypatch.setitem(app.dependency_overrides, get_session, override_session)
    try:
        yield TestClient(app), engine
    finally:
        engine.dispose()
        get_settings.cache_clear()


def test_preferences_reject_invalid_tip(preferencias_client):
    client, _ = preferencias_client
    client.cookies.set(staff_auth.COOKIE, staff_auth.sign_session(staff_auth.Principal(2, 2, "dueño")))
    path = "/negocio/preferencias"
    before = client.get(path)
    assert before.status_code == 200
    invalid = client.patch(path, json={"propina_sugerida": 5, "requiere_aprobacion": True})
    assert invalid.status_code == 422
    assert client.get(path).json() == before.json()


def test_registration_creates_business_and_owner_without_session(preferencias_client):
    client, engine = preferencias_client
    registro = {
        "nombre": "Negocio nuevo",
        "giro": "restaurante",
        "nombre_dueno": "Dueña nueva",
        "telefono": f"000{2:07d}",
        "pin": "2" * 4,
    }

    created = client.post("/negocios", json=registro)
    assert created.status_code == 201
    negocio_id = created.json()["negocio_id"]
    assert created.json() == {"negocio_id": negocio_id}
    assert "set-cookie" not in created.headers
    assert client.get("/negocio/preferencias").status_code == 401
    assert client.post("/api/negocios", json=registro).status_code == 409

    with Session(engine) as session:
        negocio = session.get(db.NegocioT, negocio_id)
        dueno, = session.exec(select(db.PersonalT)).all()
        assert len(session.exec(select(db.NegocioT)).all()) == 3
        assert negocio.nombre == registro["nombre"]
        assert dueno.negocio_id == negocio_id
        assert dueno.rol == "dueño"
        assert verify_pin(registro["pin"], dueno.pin_hash)


def test_preferences_require_owner_and_patch_only_their_business(preferencias_client):
    client, engine = preferencias_client
    path = "/api/negocio/preferencias"
    assert client.get(path).status_code == 401
    client.cookies.set(staff_auth.COOKIE, staff_auth.sign_session(staff_auth.Principal(2, 2, "operador")))
    assert client.patch(path, json={"propina_sugerida": 15}).status_code == 403
    client.cookies.set(staff_auth.COOKIE, staff_auth.sign_session(staff_auth.Principal(2, 2, "dueño")))
    assert client.patch(path, json={"negocio_id": 1}).status_code == 422
    changes = {
        "propina_sugerida": 15,
        "descuento_codi_pct": 7.5,
        "cuenta_pedida_min": 12,
        "requiere_aprobacion": True,
        "limite_consumo": 50000,
        "mensaje_bienvenida": "Bienvenida",
        "wifi_ssid": "Invitados",
        "google_review_url": "https://example.com/resena",
        "tono_bot": "cálido",
    }
    patched = client.patch(path, json=changes)
    assert patched.status_code == 200
    saved = client.get(path).json()
    assert saved == patched.json()
    assert {key: saved[key] for key in changes} == changes
    assert saved["sin_actividad_min"] == 25
    assert "ajeno_a_preferencias" not in saved

    with Session(engine) as session:
        assert session.get(db.NegocioT, 1).config_json == {}
        config = session.get(db.NegocioT, 2).config_json
        assert config["alertas"] == {
            "cuenta_pedida_min": 12, "sin_actividad_min": 25, "limite_consumo": 50000,
        }
        assert config["ajeno_a_preferencias"] is True
