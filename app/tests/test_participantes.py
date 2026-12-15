"""APY-049: participant approval. Host = first joiner; later joiners wait when the negocio asks for approval."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app import db
from app.config import get_settings
from app.main import app
from app.routers import participantes
from app.routers.mesa import get_session
from app.services import cobros, mesa, realtime, staff_auth
from app.services.pey.fake import FakePey
from app.services.staff_auth import Principal


def build(engine, requiere_aprobacion=True):
    with Session(engine) as s:
        s.add(
            db.NegocioT(
                id=1, nombre="El Fogón", giro="taqueria", config_json={"requiere_aprobacion": requiere_aprobacion}
            )
        )
        s.add(db.NegocioT(id=2, nombre="Otro", giro="cafe"))
        s.add(db.LugarT(id=4, negocio_id=1, nombre="Mesa 4", plano_x=1, plano_y=1))
        s.add(db.SesionT(id=1, lugar_id=4, abierta_en=datetime.now(UTC)))
        for i in (1, 2, 3):
            s.add(db.ClienteT(id=i, telefono_e164="+52155000000" + str(i).zfill(2), verificado_en=datetime.now(UTC)))
        s.add(db.PersonalT(id=1, negocio_id=1, nombre="Mesero", telefono="5500000001", rol="operador", pin_hash="x"))
        s.add(db.PersonalT(id=2, negocio_id=2, nombre="Ajeno", telefono="5500000002", rol="operador", pin_hash="x"))
        s.commit()


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setenv("SESSION_SECRET", "test-secret-not-real")
    get_settings.cache_clear()
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    build(engine)

    def override():
        with Session(engine) as s:
            yield s

    app.dependency_overrides[get_session] = override
    yield engine
    app.dependency_overrides.clear()
    get_settings.cache_clear()


def customer(cliente_id):
    c = TestClient(app)
    c.cookies.set(mesa.COOKIE, mesa.sign_cookie(cliente_id))
    return c


def staff(personal_id=1, negocio_id=1):
    c = TestClient(app)
    c.cookies.set(staff_auth.COOKIE, staff_auth.sign_session(Principal(personal_id, negocio_id, "operador")))
    return c


def join(cliente_id):
    return customer(cliente_id).post("/sesiones/1/unirse")


def estado(engine, participante_id):
    with Session(engine) as s:
        return s.get(db.ParticipanteT, participante_id).estado


def test_second_joiner_is_pending_when_approval_required(env):
    first = join(1)
    assert first.status_code == 200
    assert first.json()["estado"] == "activo"
    with Session(env) as s:
        assert s.get(db.SesionT, 1).anfitrion_cliente_id == 1
    sub = realtime.subscribe("negocio:1")
    sub_sesion = realtime.subscribe("sesion:1")
    second = join(2)
    assert second.status_code == 200
    assert second.json()["estado"] == "pendiente"
    assert estado(env, second.json()["participante_id"]) == "pendiente"
    assert sub.queue.get_nowait()["tipo"] == "participante_pendiente"
    assert sub_sesion.queue.get_nowait()["tipo"] == "participante_pendiente"
    sub.close()
    sub_sesion.close()


def test_without_approval_the_second_joiner_is_active(env):
    with Session(env) as s:
        negocio = s.get(db.NegocioT, 1)
        negocio.config_json = {}
        s.add(negocio)
        s.commit()
    join(1)
    assert join(2).json()["estado"] == "activo"


def test_host_approves_joiner(env):
    join(1)
    pid = join(2).json()["participante_id"]
    assert customer(3).post(f"/sesiones/1/participantes/{pid}/aprobar").status_code in (401, 403)
    join(3)  # pending too: not the host, cannot decide
    assert customer(3).post(f"/sesiones/1/participantes/{pid}/aprobar").status_code == 403
    sub = realtime.subscribe("sesion:1")
    r = customer(1).post(f"/sesiones/1/participantes/{pid}/aprobar")
    assert r.status_code == 200
    assert estado(env, pid) == "activo"
    with Session(env) as s:
        assert s.get(db.ParticipanteT, pid).aprobado_por == 1
    assert sub.queue.get_nowait()["tipo"] == "participante_aprobado"
    sub.close()
    # a decided participant cannot be decided again
    assert customer(1).post(f"/sesiones/1/participantes/{pid}/rechazar").status_code == 409


def test_host_rejects_joiner(env):
    join(1)
    pid = join(2).json()["participante_id"]
    assert customer(1).post(f"/sesiones/1/participantes/{pid}/rechazar").status_code == 200
    assert estado(env, pid) == "rechazado"


def test_staff_decides_after_60_seconds(env, monkeypatch):
    join(1)
    pid = join(2).json()["participante_id"]
    assert staff().post(f"/sesiones/1/participantes/{pid}/aprobar").status_code == 409
    assert estado(env, pid) == "pendiente"
    monkeypatch.setattr(participantes.service, "_now", lambda: datetime.now(UTC) + timedelta(seconds=61))
    # staff of another negocio never decides
    assert staff(2, 2).post(f"/sesiones/1/participantes/{pid}/aprobar").status_code == 403
    assert staff().post(f"/sesiones/1/participantes/{pid}/aprobar").status_code == 200
    assert estado(env, pid) == "activo"


def test_removed_participant_cannot_be_charged(env):
    join(1)
    pid = join(2).json()["participante_id"]
    customer(1).post(f"/sesiones/1/participantes/{pid}/aprobar")
    sub = realtime.subscribe("negocio:1")
    assert customer(3).post(f"/sesiones/1/participantes/{pid}/remover").status_code in (401, 403)
    assert staff().post(f"/sesiones/1/participantes/{pid}/remover").status_code == 200
    assert estado(env, pid) == "removido"
    assert sub.queue.get_nowait()["tipo"] == "participante_removido"
    sub.close()
    # the removed participant cannot rejoin either
    assert join(2).json()["estado"] == "removido"
    with Session(env) as s:
        sesion = s.get(db.SesionT, 1)
        sesion.estado = "CUENTA_PEDIDA"
        s.add(sesion)
        s.add(db.ProductoT(id=1, negocio_id=1, nombre="Taco", tipo="plato", precio_base=9200))
        s.add(db.CargoT(sesion_id=1, producto_id=1, cantidad=2, precio_unitario_congelado=9200))
        s.commit()
        with pytest.raises(cobros.CobroRefused):
            cobros.charge_session(s, 1, FakePey(), [pid])


def test_host_can_remove_but_not_the_host_itself(env):
    join(1)
    pid = join(2).json()["participante_id"]
    customer(1).post(f"/sesiones/1/participantes/{pid}/aprobar")
    with Session(env) as s:
        host_pid = s.exec(select(db.ParticipanteT.id).where(db.ParticipanteT.cliente_id == 1)).one()
    assert customer(1).post(f"/sesiones/1/participantes/{host_pid}/remover").status_code == 409
    assert customer(1).post(f"/sesiones/1/participantes/{pid}/remover").status_code == 200


def otp_join(phone, token="mesa-cuatro"):
    return TestClient(app).post(
        "/api/auth/otp/verificar",
        json={"qr_token": token, "telefono": phone, "codigo": mesa.OTP_DEMO_CODE, "consentimiento": True},
    )


def test_qr_otp_join_respects_approval(env):
    with Session(env) as s:
        s.add(db.LetreroT(qr_token="mesa-cuatro", lugar_id=4, marker_id=4))
        s.commit()
    sub = realtime.subscribe("negocio:1")
    first = otp_join("5512345678")
    second = otp_join("5587654321")
    assert first.status_code == 200
    assert second.status_code == 200
    with Session(env) as s:
        first_p = s.get(db.ParticipanteT, first.json()["participante_id"])
        assert s.get(db.SesionT, 1).anfitrion_cliente_id == first_p.cliente_id
        assert first_p.estado == "activo"
        assert s.get(db.ParticipanteT, second.json()["participante_id"]).estado == "pendiente"
    tipos = []
    while not sub.queue.empty():
        tipos.append(sub.queue.get_nowait()["tipo"])
    assert "participante_pendiente" in tipos
    sub.close()


def test_join_with_unset_host_keeps_first_active_as_host(env):
    # a first participant exists but anfitrion_cliente_id was never set (lost race, older rows)
    with Session(env) as s:
        s.add(db.ParticipanteT(sesion_id=1, cliente_id=1, estado="activo"))
        s.commit()
    assert join(2).json()["estado"] == "pendiente"
    with Session(env) as s:
        assert s.get(db.SesionT, 1).anfitrion_cliente_id == 1


def test_concurrent_first_joins_keep_one_open_session(env):
    import threading

    from app.services import participantes

    with Session(env) as s:
        for sesion in s.exec(select(db.SesionT)).all():
            sesion.estado = "CERRADA"
            s.add(sesion)
        s.commit()
    barrier = threading.Barrier(2)

    def go(phone):
        barrier.wait()
        with Session(env) as s:
            participantes.join_by_phone(s, 4, phone)

    threads = [threading.Thread(target=go, args=(p,)) for p in ("+5215511111111", "+5215522222222")]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    with Session(env) as s:
        abiertas = s.exec(select(db.SesionT).where(db.SesionT.lugar_id == 4, db.SesionT.estado == "ABIERTA")).all()
        assert len(abiertas) == 1
        assert abiertas[0].anfitrion_cliente_id is not None


def test_host_lists_participants_with_state(env):
    join(1)
    pid = join(2).json()["participante_id"]
    for who in (customer(1), staff()):
        body = who.get("/sesiones/1/participantes")
        assert body.status_code == 200
        rows = {r["participante_id"]: r for r in body.json()["participantes"]}
        assert len(rows) == 2
        assert rows[pid]["estado"] == "pendiente"
        assert rows[pid]["es_host"] is False
        assert rows[pid]["pendiente_desde"] is not None
        assert "nombre" in rows[pid]
        assert not any("telefono" in k for k in rows[pid])
        assert next(r for r in rows.values() if r["es_host"])["estado"] == "activo"
    assert customer(2).get("/sesiones/1/participantes").status_code == 403


def test_non_member_gets_403(env):
    join(1)
    join(2)
    assert customer(3).get("/sesiones/1/participantes").status_code == 403
    assert staff(2, 2).get("/sesiones/1/participantes").status_code == 403
    assert TestClient(app).get("/sesiones/1/participantes").status_code == 403


def test_participante_event_includes_nombre(env):
    with Session(env) as s:
        c = s.get(db.ClienteT, 2)
        c.nombre_opcional = "Ana"
        s.add(c)
        s.commit()
    join(1)
    sub = realtime.subscribe("sesion:1")
    join(2)
    assert sub.queue.get_nowait()["detalle"]["nombre"] == "Ana"
    sub.close()


def listing(client):
    return client.get("/sesiones/1/participantes")


def test_participantes_get_lists_pending_with_name_and_persisted_time(env):
    with Session(env) as s:
        s.get(db.ClienteT, 2).nombre_opcional = "Ana"
        s.commit()
    join(1)
    before = int(datetime.now(UTC).timestamp())
    pid = join(2).json()["participante_id"]
    rows = {r["participante_id"]: r for r in listing(customer(1)).json()["participantes"]}
    assert rows[pid]["nombre"] == "Ana"
    since = rows[pid]["pendiente_desde"]
    assert isinstance(since, int)
    assert before - 1 <= since <= int(datetime.now(UTC).timestamp()) + 1
    assert all(r["pendiente_desde"] is None for i, r in rows.items() if i != pid)


def test_participantes_get_denies_outsider(env):
    join(1)
    pid = join(2).json()["participante_id"]
    assert listing(customer(2)).status_code == 403  # pending
    assert listing(customer(3)).status_code == 403
    assert listing(staff(2, 2)).status_code == 403
    customer(1).post(f"/sesiones/1/participantes/{pid}/aprobar")
    assert listing(customer(2)).status_code == 200  # an active participant may read
    customer(1).post(f"/sesiones/1/participantes/{pid}/remover")
    assert listing(customer(2)).status_code == 403


def test_participantes_get_marks_host_and_caller(env):
    host_pid = join(1).json()["participante_id"]
    pid = join(2).json()["participante_id"]
    customer(1).post(f"/sesiones/1/participantes/{pid}/aprobar")
    body = listing(customer(1)).json()
    assert (body.get("participante_id"), body.get("es_anfitrion")) == (host_pid, True)
    assert {r["participante_id"]: r.get("es_anfitrion") for r in body["participantes"]} == {host_pid: True, pid: False}
    body = listing(customer(2)).json()
    assert (body.get("participante_id"), body.get("es_anfitrion")) == (pid, False)
    body = listing(staff()).json()
    assert (body["participante_id"], body["es_anfitrion"]) == (None, False)


def test_participante_events_include_nombre(env):
    with Session(env) as s:
        s.add(db.LetreroT(qr_token="mesa-cuatro", lugar_id=4, marker_id=4))
        s.commit()
    sub = realtime.subscribe("negocio:1")
    response = TestClient(app).post(
        "/api/auth/otp/verificar",
        json={
            "qr_token": "mesa-cuatro",
            "telefono": "5512345678",
            "codigo": mesa.OTP_DEMO_CODE,
            "consentimiento": True,
            "nickname": "Luis",
        },
    )
    assert response.status_code == 200
    event = sub.queue.get_nowait()
    sub.close()
    assert event["tipo"] == "participante_unido"
    assert event["detalle"].get("nombre") == "Luis"
