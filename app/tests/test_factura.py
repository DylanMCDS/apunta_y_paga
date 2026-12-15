"""APY-093: CFDI invoice for a paid ticket. Fake data only."""

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app import db
from app.config import get_settings
from app.main import app
from app.routers import factura as factura_router
from app.routers.webhooks import get_session
from app.services import mesa
from app.services.factura import datos, pac, servicio
from app.services.pey import llaves
from app.services.whatsapp.commands import Context
from app.services.whatsapp.commands import factura as factura_cmd

RFC = "XAXX010101000"
RAZON = "Cliente Demo SA de CV"
REGIMEN = "601"
CP = "06600"


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setenv("ENCRYPTION_KEY", Fernet.generate_key().decode())
    monkeypatch.setenv("PAC_PROVIDER", "fake")
    monkeypatch.setenv("STAFF_AUTH", "false")
    get_settings.cache_clear()
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        s.add(db.NegocioT(id=1, nombre="El Fogón", giro="taqueria"))
        s.add(db.LugarT(id=4, negocio_id=1, nombre="Mesa 4", plano_x=1, plano_y=1))
        s.add(db.ClienteT(id=1, telefono_e164="+5215500000001"))
        s.add(db.ClienteT(id=2, telefono_e164="+5215500000002"))
        s.add(db.ClienteT(id=3, telefono_e164="+5215500000003"))
        s.add(db.SesionT(id=1, lugar_id=4, estado="PAGADA"))
        s.add(db.SesionT(id=2, lugar_id=4, estado="ABIERTA"))
        s.commit()
        s.add(db.ParticipanteT(id=11, sesion_id=1, cliente_id=1))
        s.add(db.ParticipanteT(id=12, sesion_id=1, cliente_id=2))
        s.add(db.ParticipanteT(id=21, sesion_id=2, cliente_id=1))
        s.commit()
        s.add(
            db.CobroT(
                id=1, sesion_id=1, participante_id=11, monto=9000, propina=0,
                metodo="codi_push", estado="PAGADO", idempotency_key="k1",
            )
        )
        s.add(
            db.CobroT(
                id=2, sesion_id=1, participante_id=12, monto=5000, propina=0,
                metodo="codi_push", estado="PAGADO", idempotency_key="k2",
            )
        )
        s.add(
            db.CobroT(
                id=3, sesion_id=2, participante_id=21, monto=4000, propina=0,
                metodo="codi_push", estado="CREADO", idempotency_key="k3",
            )
        )
        s.commit()

    def override():
        with Session(engine) as s:
            yield s

    app.dependency_overrides[get_session] = override
    app.dependency_overrides[factura_router.get_session] = override
    client = TestClient(app)
    yield {"client": client, "engine": engine}
    app.dependency_overrides.clear()
    get_settings.cache_clear()


def _cookie(cliente_id: int) -> dict:
    return {"Cookie": f"apy_cliente={mesa.sign_cookie(cliente_id)}"}


def _session(engine) -> Session:
    return Session(engine)


def test_invalid_rfc_is_rejected(env):
    with pytest.raises(datos.DatosInvalidos):
        datos.validar("XAXX01010100", RAZON, REGIMEN, CP)  # 12 chars: not a valid RFC
    with pytest.raises(datos.DatosInvalidos):
        datos.validar("xaxx010101000", RAZON, REGIMEN, CP)  # lowercase
    with pytest.raises(datos.DatosInvalidos):
        datos.validar(RFC, RAZON, REGIMEN, "6600")  # CP must be 5 digits
    with pytest.raises(datos.DatosInvalidos):
        datos.validar(RFC, "", REGIMEN, CP)  # razón social required
    ok = datos.validar(RFC, RAZON, REGIMEN, CP)
    assert ok.rfc == RFC and ok.cp == CP

    r = env["client"].post(
        "/sesiones/1/factura",
        json={"rfc": "BAD", "razon_social": RAZON, "regimen_fiscal": REGIMEN, "cp": CP},
        headers=_cookie(1),
    )
    assert r.status_code == 422


def test_fiscal_data_stored_encrypted(env):
    with _session(env["engine"]) as s:
        datos.guardar(s, 1, 1, datos.validar(RFC, RAZON, REGIMEN, CP))
    with _session(env["engine"]) as s:
        fila = s.exec(select(db.ClienteNegocioT)).one()
        blob = fila.datos_factura_cifrados
        assert blob
        assert RFC not in blob and RAZON not in blob and CP not in blob
        assert "{" not in blob  # not plaintext JSON either
        leido = datos.leer(s, 1, 1)
        assert leido is not None and leido.rfc == RFC and leido.razon_social == RAZON


def test_fiscal_data_refused_without_encryption_key(env, monkeypatch):
    monkeypatch.setenv("ENCRYPTION_KEY", "")
    get_settings.cache_clear()
    with _session(env["engine"]) as s:
        with pytest.raises(llaves.LlavesError):
            datos.guardar(s, 1, 1, datos.validar(RFC, RAZON, REGIMEN, CP))
        assert s.exec(select(db.ClienteNegocioT)).all() == []


def test_invoice_refused_before_paid(env):
    with _session(env["engine"]) as s:
        datos.guardar(s, 1, 1, datos.validar(RFC, RAZON, REGIMEN, CP))
    # session 2 is still ABIERTA: refused even though the customer has datos and a participant row
    r = env["client"].post("/sesiones/2/factura", headers=_cookie(1))
    assert r.status_code == 409
    with _session(env["engine"]) as s:
        with pytest.raises(servicio.FacturaRefused) as e:
            servicio.facturar(s, 2, 1, pac.FakePac())
        assert e.value.status == 409


def test_fake_pac_stamps_and_flags_demo(env):
    with _session(env["engine"]) as s:
        datos.guardar(s, 1, 1, datos.validar(RFC, RAZON, REGIMEN, CP))
    r = env["client"].post("/sesiones/1/factura", headers=_cookie(1))
    assert r.status_code == 200
    body = r.json()
    assert body["demo_data"] is True
    assert body["monto_cents"] == 9000
    assert body["uuid"] and body["pdf_url"] and body["xml_url"]

    stamp = pac.FakePac().stamp(datos.validar(RFC, RAZON, REGIMEN, CP), 9000, "ref-1")
    assert stamp.demo_data is True


def test_customer_invoices_only_own_paid_ticket(env):
    with _session(env["engine"]) as s:
        datos.guardar(s, 2, 1, datos.validar("AAA010101AAA", "Otro Demo", REGIMEN, CP))
    # cliente 2 is a paid participant of session 1: gets their own 5000, never 9000
    r = env["client"].post("/sesiones/1/factura", headers=_cookie(2))
    assert r.status_code == 200
    assert r.json()["monto_cents"] == 5000
    assert "XAXX010101000" not in r.text
    # cliente 3 is not in session 1 at all
    r = env["client"].post("/sesiones/1/factura", headers=_cookie(3))
    assert r.status_code == 403
    # no cookie: no identity, no invoice
    r = env["client"].post("/sesiones/1/factura")
    assert r.status_code == 401


def test_whatsapp_factura_asks_format_when_fields_missing(env):
    with _session(env["engine"]) as s:
        cliente = s.get(db.ClienteT, 1)
        participante = s.get(db.ParticipanteT, 11)
        sesion = s.get(db.SesionT, 1)
        lugar = s.get(db.LugarT, 4)
        ctx = Context(s, "+5215500000001", "FACTURA", cliente, participante, sesion, lugar)
        respuesta = factura_cmd.handler(ctx)
        assert "RFC" in respuesta and "|" in respuesta  # the expected format is shown
        assert datos.leer(s, 1, 1) is None  # nothing stored from an incomplete message
        ctx.texto = f"FACTURA RFC {RFC} | {RAZON} | {REGIMEN} | {CP}"
        respuesta = factura_cmd.handler(ctx)
        assert "PDF" in respuesta and "demo" in respuesta.lower()
        assert datos.leer(s, 1, 1).rfc == RFC
