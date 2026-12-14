from datetime import UTC, datetime

from sqlmodel import Session, select

from app import db
from app.services import privacidad
from app.services.mesa import OTP_DEMO_CODE
from app.tests.test_mesa import PHONE

pytest_plugins = ["app.tests.test_mesa"]  # registers the `client` fixture without redefining it


def body(nickname=None):
    return {
        "qr_token": "mesa-cuatro",
        "telefono": PHONE,
        "codigo": OTP_DEMO_CODE,
        "consentimiento": True,
        "nickname": nickname,
    }


def test_returning_customer_is_recognized_without_otp(client):
    http, _ = client
    first = http.post("/api/auth/otp/verificar", json=body("Ana"))
    assert first.status_code == 200
    # same browser (cookie jar), no phone, no code
    again = http.post("/api/auth/otp/verificar", json={"qr_token": "mesa-cuatro", "consentimiento": True})
    assert again.status_code == 200
    assert again.json()["participante_id"] == first.json()["participante_id"]
    assert again.json()["nombre"] == "Ana"
    # a fresh browser without the cookie still needs the code
    http.cookies.clear()
    anon = http.post("/api/auth/otp/verificar", json={"qr_token": "mesa-cuatro", "consentimiento": True})
    assert anon.status_code == 400


def test_nickname_is_shown_on_map_payload(client):
    http, _ = client
    http.post("/api/auth/otp/verificar", json=body("  Ana  "))
    mesa = next(m for m in http.get("/api/negocio/mapa").json()["mesas"] if m["lugar_id"] == 4)
    assert [p["nombre"] for p in mesa["participantes"]] == ["Ana"]


def test_arco_delete_erases_personal_data(client):
    http, engine = client
    assert http.post("/api/auth/otp/verificar", json=body("Ana")).status_code == 200
    with Session(engine) as s:
        cliente = s.exec(select(db.ClienteT)).one()
        participante = s.exec(select(db.ParticipanteT)).one()
        s.add(db.ClienteNegocioT(cliente_id=cliente.id, negocio_id=1, acepta_historial=True, visitas=3))
        s.add(
            db.CobroT(
                sesion_id=participante.sesion_id,
                participante_id=participante.id,
                monto=5000,
                metodo="codi_push",
                estado="PAGADO",
                pey_referencia="tx-1",
                idempotency_key="k-1",
            )
        )
        s.commit()
    res = http.delete("/api/clientes/yo")
    assert res.status_code == 200
    assert res.json()["conservado"] == ["tickets"]
    with Session(engine) as s:
        cliente = s.exec(select(db.ClienteT)).one()
        assert PHONE not in cliente.telefono_e164
        assert cliente.nombre_opcional is None and cliente.verificado_en is None
        assert s.exec(select(db.ClienteNegocioT)).all() == []
        assert len(s.exec(select(db.CobroT)).all()) == 1  # the ticket the business must keep
    assert http.delete("/api/clientes/yo").status_code == 401  # cookie is gone


def test_closing_session_purges_participation(client):
    _, engine = client
    with Session(engine) as s:
        sesion = db.SesionT(lugar_id=4, estado="PAGADA", abierta_en=datetime.now(UTC))
        s.add(sesion)
        a = db.ClienteT(telefono_e164="+525500000001")
        b = db.ClienteT(telefono_e164="+525500000002")
        s.add_all([a, b])
        s.flush()
        s.add_all(
            [
                db.ParticipanteT(sesion_id=sesion.id, cliente_id=a.id),
                db.ParticipanteT(sesion_id=sesion.id, cliente_id=b.id),
                db.ClienteNegocioT(cliente_id=a.id, negocio_id=1, acepta_historial=True, visitas=1),
                db.ClienteNegocioT(cliente_id=b.id, negocio_id=1, acepta_historial=False, visitas=1),
            ]
        )
        s.commit()
        privacidad.cerrar_sesion(s, sesion.id)
        assert s.get(db.SesionT, sesion.id).estado == "CERRADA"
        assert s.exec(select(db.ParticipanteT)).all() == []
        kept = s.exec(select(db.ClienteNegocioT)).all()
        assert [(k.cliente_id, k.acepta_historial) for k in kept] == [(a.id, True)]


def test_arco_unpaid_charge_is_not_a_retained_ticket(client):
    http, engine = client
    assert http.post("/api/auth/otp/verificar", json=body("Ana")).status_code == 200
    with Session(engine) as s:
        participante = s.exec(select(db.ParticipanteT)).one()
        s.add(
            db.CobroT(
                sesion_id=participante.sesion_id,
                participante_id=participante.id,
                monto=5000,
                metodo="codi_push",
                estado="CREADO",
                idempotency_key="k-open",
            )
        )
        s.commit()
    res = http.delete("/api/clientes/yo")
    assert res.status_code == 200
    assert res.json()["conservado"] == []
    with Session(engine) as s:
        assert s.exec(select(db.ParticipanteT)).all() == []
        assert s.exec(select(db.CobroT)).all() == []


def _cobro(participante, estado, key, ref=None):
    return db.CobroT(
        sesion_id=participante.sesion_id,
        participante_id=participante.id,
        monto=5000,
        metodo="codi_push",
        estado=estado,
        pey_referencia=ref,
        idempotency_key=key,
    )


def test_arco_keeps_pending_charge_for_reconciliation(client):
    http, engine = client
    assert http.post("/api/auth/otp/verificar", json=body("Ana")).status_code == 200
    with Session(engine) as s:
        participante = s.exec(select(db.ParticipanteT)).one()
        s.add(_cobro(participante, "ENVIADO", "k-pend", ref="tx-pend"))
        s.commit()
    assert http.delete("/api/clientes/yo").status_code == 200
    with Session(engine) as s:
        cobro = s.exec(select(db.CobroT)).one()
        assert cobro.estado == "ENVIADO" and cobro.pey_referencia == "tx-pend"
        assert s.exec(select(db.ClienteT)).one().nombre_opcional is None


def test_arco_purges_unpaid_charges_even_next_to_a_paid_one(client):
    http, engine = client
    assert http.post("/api/auth/otp/verificar", json=body("Ana")).status_code == 200
    with Session(engine) as s:
        participante = s.exec(select(db.ParticipanteT)).one()
        s.add(_cobro(participante, "PAGADO", "k-paid", ref="tx-paid"))
        s.add(_cobro(participante, "EXPIRADO", "k-exp", ref="tx-exp"))
        s.commit()
    res = http.delete("/api/clientes/yo")
    assert res.json()["conservado"] == ["tickets"]
    with Session(engine) as s:
        assert [c.estado for c in s.exec(select(db.CobroT)).all()] == ["PAGADO"]
