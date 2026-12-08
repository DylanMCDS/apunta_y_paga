import asyncio
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, create_engine, select

from app import db
from app.main import app
from app.routers.mesa import get_session
from app.services import realtime
from app.services.mesa import OTP_DEMO_CODE

PHONE = "5512345678"


@pytest.fixture
def client():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    db.init_db(engine)
    with Session(engine) as session:
        session.add(
            db.NegocioT(id=1, nombre="El Fogón", giro="taquería", config_json={"demo_data": True})
        )
        session.flush()
        session.add(db.LugarT(id=4, negocio_id=1, nombre="Mesa 4", plano_x=1, plano_y=1))
        session.flush()
        session.add_all(
            [
                db.LetreroT(qr_token="mesa-cuatro", lugar_id=4, marker_id=4),
                db.LetreroT(
                    qr_token="viejo",
                    lugar_id=4,
                    marker_id=5,
                    revocado_en=datetime(2026, 12, 6, tzinfo=UTC),
                ),
            ]
        )
        session.commit()

    def override_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    try:
        yield TestClient(app), engine
    finally:
        del app.dependency_overrides[get_session]
        engine.dispose()


def verify(http, code=OTP_DEMO_CODE, token="mesa-cuatro", phone=PHONE):
    return http.post(
        "/api/auth/otp/verificar",
        json={"qr_token": token, "telefono": phone, "codigo": code, "consentimiento": True},
    )


def test_opens_mesa_4_for_valid_token(client):
    http, _ = client

    response = http.get("/api/l/mesa-cuatro")

    assert response.status_code == 200
    body = response.json()
    assert body["negocio"] == "El Fogón"
    assert body["lugar"] == "Mesa 4"
    assert body["demo_data"] is True


def test_rejects_revoked_letrero_token(client):
    http, _ = client

    assert http.get("/api/l/viejo").status_code == 404
    assert http.get("/api/l/no-existe").status_code == 404
    assert verify(http, token="viejo").status_code == 404


def test_simulated_otp_verifies_number_and_flags_demo_data(client):
    http, engine = client

    assert verify(http, code="000000").status_code == 400
    with Session(engine) as session:
        assert session.exec(select(db.ClienteT)).first() is None

    response = verify(http)

    assert response.status_code == 200
    assert response.json()["demo_data"] is True
    assert "apy_cliente" in response.cookies
    with Session(engine) as session:
        cliente = session.exec(select(db.ClienteT)).one()
        assert cliente.telefono_e164 == "+525512345678"
        assert cliente.verificado_en is not None
        participante = session.exec(select(db.ParticipanteT)).one()
        assert participante.estado == "activo"
        assert participante.cliente_id == cliente.id
    # the remembered cookie lets the page skip the OTP next time
    assert http.get("/api/l/mesa-cuatro").json()["participante_id"] == participante.id


def test_joining_publishes_participante_unido(client):
    http, _ = client
    sub = realtime.subscribe("negocio:1")
    try:
        assert verify(http).status_code == 200
        assert verify(http).status_code == 200  # joining again is idempotent
        event = asyncio.run(asyncio.wait_for(sub.get(), 1))
        assert sub.queue.empty()
    finally:
        sub.close()

    assert event["tipo"] == "participante_unido"
    assert event["topic"] == "negocio:1"
    assert event["detalle"]["lugar_id"] == 4


def test_html_visit_to_unknown_token_is_404_and_otp_path_without_api_prefix(client):
    http, _ = client
    html = {"accept": "text/html"}
    assert http.get("/l/no-existe", headers=html).status_code == 404
    assert http.get("/l/viejo", headers=html).status_code == 404
    body = {
        "qr_token": "mesa-cuatro",
        "telefono": PHONE,
        "codigo": OTP_DEMO_CODE,
        "consentimiento": True,
    }
    r = http.post("/auth/otp/verificar", json=body)
    assert r.status_code == 200 and r.json()["demo_data"] is True


def test_joined_customer_keeps_bill_and_sees_own_cobro_after_cuenta_pedida(client):
    http, engine = client
    verify(http)
    with Session(engine) as session:
        sesion = session.exec(select(db.SesionT)).one()
        part = session.exec(select(db.ParticipanteT)).one()
        sesion.estado = "COBRANDO"
        session.add(
            db.CobroT(
                sesion_id=sesion.id,
                participante_id=part.id,
                monto=5000,
                metodo="codi_push",
                estado="CREADO",
                idempotency_key="k1",
            )
        )
        session.commit()
    body = http.get("/api/l/mesa-cuatro").json()
    assert body["participante_id"] is not None
    assert body["estado"] == "COBRANDO"
    assert body["cuenta"] is not None
    assert body["cobro"]["monto_cents"] == 5000
    assert body["cobro"]["estado"] == "CREADO"


def test_whatsapp_inbound_join_publishes_participante_unido_once(client):
    from app.services.whatsapp.fake import FakeWhatsApp

    _, engine = client
    message = {"from": "5215500000009", "type": "text", "text": {"body": "Código: mesa-cuatro"}}
    payload = {"entry": [{"changes": [{"value": {"messages": [message]}}]}]}
    fake = FakeWhatsApp()
    sub = realtime.subscribe("negocio:1")
    try:
        with Session(engine) as session:
            fake.handle_inbound(session, payload)
            fake.handle_inbound(session, payload)  # same sender again: no new event
        event = asyncio.run(asyncio.wait_for(sub.get(), 1))
        assert sub.queue.empty()
    finally:
        sub.close()

    assert event["tipo"] == "participante_unido"
    assert event["topic"] == "negocio:1"
    assert event["detalle"]["lugar_id"] == 4


def test_join_from_worker_thread_wakes_subscriber_on_its_own_loop(client):
    import anyio

    from app.services import mesa

    _, engine = client

    async def scenario():
        sub = realtime.subscribe("negocio:1")
        try:
            waiting = asyncio.ensure_future(sub.get())
            await asyncio.sleep(0)

            def join_in_thread():
                with Session(engine) as session:
                    letrero = session.exec(
                        select(db.LetreroT).where(db.LetreroT.qr_token == "mesa-cuatro")
                    ).one()
                    mesa.join(session, letrero, PHONE)

            await anyio.to_thread.run_sync(join_in_thread)
            return await asyncio.wait_for(waiting, 1)
        finally:
            sub.close()

    event = asyncio.run(scenario(), debug=True)
    assert event["tipo"] == "participante_unido"
