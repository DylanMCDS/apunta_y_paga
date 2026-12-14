"""Step 1 of IDEA.md §4: a customer scans the table QR and joins (simulated OTP)."""

import hashlib
import hmac
import re
from datetime import UTC, datetime

from anyio import from_thread
from sqlmodel import Session, col, select

from app import db
from app.config import get_settings
from app.services import realtime

# demo_data: the OTP is simulated, any phone verifies with this code.
OTP_DEMO_CODE = "123456"
COOKIE = "apy_cliente"


def normalize_phone(raw: str) -> str | None:
    """Mexican numbers: 10 digits (or +52 / 52 prefixed). Returns E.164 or None."""
    digits = re.sub(r"\D", "", raw)
    if len(digits) == 10:
        return "+52" + digits
    if len(digits) == 12 and digits.startswith("52"):
        return "+" + digits
    return None


def active_letrero(session: Session, token: str) -> db.LetreroT | None:
    letrero = session.get(db.LetreroT, token)
    return letrero if letrero is not None and letrero.revocado_en is None else None


def _secret() -> bytes:
    s = get_settings()
    return (s.pey_webhook_secret or s.whatsapp_app_secret or "demo-cookie-key").encode()


def sign_cookie(cliente_id: int) -> str:
    mac = hmac.new(_secret(), str(cliente_id).encode(), hashlib.sha256).hexdigest()[:32]
    return f"{cliente_id}.{mac}"


def read_cookie(value: str | None) -> int | None:
    if not value or "." not in value:
        return None
    raw, _, _ = value.partition(".")
    if raw.isdigit() and hmac.compare_digest(sign_cookie(int(raw)), value):
        return int(raw)
    return None


def open_sesion(session: Session, lugar_id: int) -> db.SesionT | None:
    return session.exec(
        select(db.SesionT)
        .where(db.SesionT.lugar_id == lugar_id, db.SesionT.estado == "ABIERTA")
        .order_by(col(db.SesionT.id))
    ).first()


def participante_of(session: Session, sesion_id: int | None, cliente_id: int | None):
    if sesion_id is None or cliente_id is None:
        return None
    return session.exec(
        select(db.ParticipanteT).where(
            db.ParticipanteT.sesion_id == sesion_id,
            db.ParticipanteT.cliente_id == cliente_id,
        )
    ).first()


def table_info(session: Session, letrero: db.LetreroT, cliente_id: int | None = None) -> dict:
    lugar = session.get(db.LugarT, letrero.lugar_id)
    negocio = session.get(db.NegocioT, lugar.negocio_id)
    sesion = open_sesion(session, lugar.id)
    participante = participante_of(session, sesion.id if sesion else None, cliente_id)
    if sesion is None and cliente_id is not None:
        # the table moved past ABIERTA (cuenta pedida, cobrando...): keep the customer's own live session
        sesion, participante = _live_sesion_of(session, lugar.id, cliente_id) or (sesion, None)
    cobro = _cobro_of(session, sesion.id, participante.id) if sesion and participante else None
    return {
        "negocio": negocio.nombre,
        "lugar": lugar.nombre,
        "sesion_id": sesion.id if sesion else None,
        "estado": sesion.estado if sesion else None,
        "participante_id": participante.id if participante else None,
        "demo_data": bool((negocio.config_json or {}).get("demo_data")),
        "cuenta": bill(session, sesion.id) if sesion else None,
        "cobro": cobro,
    }


def _live_sesion_of(session: Session, lugar_id: int, cliente_id: int):
    return session.exec(
        select(db.SesionT, db.ParticipanteT)
        .join(db.ParticipanteT, col(db.ParticipanteT.sesion_id) == col(db.SesionT.id))
        .where(
            db.SesionT.lugar_id == lugar_id,
            db.ParticipanteT.cliente_id == cliente_id,
            col(db.SesionT.estado).in_(("CUENTA_PEDIDA", "COBRANDO", "PARCIAL", "PAGADA")),
        )
        .order_by(col(db.SesionT.id).desc())
    ).first()


def _cobro_of(session: Session, sesion_id: int, participante_id: int) -> dict | None:
    """The customer's latest charge (pey keeps the QR/link; we only show its state)."""
    cobro = session.exec(
        select(db.CobroT)
        .where(db.CobroT.sesion_id == sesion_id, db.CobroT.participante_id == participante_id)
        .order_by(col(db.CobroT.id).desc())
    ).first()
    if cobro is None:
        return None
    return {
        "monto_cents": cobro.monto + cobro.propina,
        "estado": cobro.estado,
        "metodo": cobro.metodo,
    }


def bill(session: Session, sesion_id: int) -> dict:
    rows = session.exec(
        select(db.CargoT, db.ProductoT)
        .join(db.ProductoT, col(db.ProductoT.id) == col(db.CargoT.producto_id))
        .where(db.CargoT.sesion_id == sesion_id)
        .order_by(col(db.CargoT.id))
    ).all()
    lineas = [
        {
            "producto_id": p.id,
            "nombre": p.nombre,
            "cantidad": c.cantidad,
            "precio_unitario_cents": c.precio_unitario_congelado,
            "subtotal_cents": c.cantidad * c.precio_unitario_congelado,
        }
        for c, p in rows
    ]
    return {"lineas": lineas, "subtotal_cents": sum(x["subtotal_cents"] for x in lineas)}


def _publish(topic: str, event: dict) -> None:
    """Publish on the app's event loop: sync endpoints run in a threadpool and asyncio queues are not thread-safe."""
    delivered = False

    def deliver() -> None:
        nonlocal delivered
        delivered = True
        realtime.publish(topic, event)

    try:
        from_thread.run_sync(deliver)
    except RuntimeError:
        if delivered:
            raise
        realtime.publish(topic, event)  # no anyio loop (sync caller): publish directly


def _announce_joined(sesion: db.SesionT, lugar: db.LugarT, participante: db.ParticipanteT) -> None:
    topic = f"negocio:{lugar.negocio_id}"
    _publish(
        topic,
        {
            "tipo": "participante_unido",
            "topic": topic,
            "sesion_id": sesion.id,
            "estado": sesion.estado,
            "detalle": {"lugar_id": lugar.id, "participante_id": participante.id},
        },
    )


def join(
    session: Session, letrero: db.LetreroT, phone: str, nickname: str | None = None
) -> tuple[db.ClienteT, db.ParticipanteT]:
    """Verify the phone, open or reuse the table session and add an active participant."""
    cliente = session.exec(
        select(db.ClienteT).where(db.ClienteT.telefono_e164 == phone)
    ).first()
    if cliente is None:
        cliente = db.ClienteT(telefono_e164=phone)
        session.add(cliente)
    nickname = (nickname or "").strip()[:40]
    if nickname:
        cliente.nombre_opcional = nickname
    if cliente.verificado_en is None:
        cliente.verificado_en = datetime.now(UTC)
    sesion = open_sesion(session, letrero.lugar_id)
    if sesion is None:
        sesion = db.SesionT(lugar_id=letrero.lugar_id, abierta_en=datetime.now(UTC))
        session.add(sesion)
    session.flush()
    participante = participante_of(session, sesion.id, cliente.id)
    created = participante is None
    if created:
        participante = db.ParticipanteT(sesion_id=sesion.id, cliente_id=cliente.id)
        session.add(participante)
    session.commit()
    if created:
        lugar = session.get(db.LugarT, letrero.lugar_id)
        _announce_joined(sesion, lugar, participante)
    return cliente, participante


def _announce_whatsapp_joins() -> None:
    """Wrap port.process_inbound so a join by WhatsApp publishes participante_unido like join()."""
    from app.services.whatsapp import port

    original = port.process_inbound
    if getattr(original, "_announces_joins", False):
        return

    def process_inbound(session: Session, payload: dict) -> list[tuple[str, str]]:
        before = set(session.exec(select(db.ParticipanteT.id)).all())
        replies = original(session, payload)
        for participante in session.exec(select(db.ParticipanteT)).all():
            if participante.id in before:
                continue
            sesion = session.get(db.SesionT, participante.sesion_id)
            lugar = session.get(db.LugarT, sesion.lugar_id)
            _announce_joined(sesion, lugar, participante)
        return replies

    process_inbound._announces_joins = True  # type: ignore[attr-defined]
    port.process_inbound = process_inbound


_announce_whatsapp_joins()
