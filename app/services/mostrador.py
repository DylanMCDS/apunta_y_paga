"""APY-070: modo mostrador. One place "Mostrador" per business; each scan puts a verified
customer in a queue. Every queue entry is its own session at that place, so a turn is
charged through the normal APY-015 path (cobros.charge_session)."""

import hashlib
import hmac
import threading
import time
from datetime import UTC, datetime

from sqlmodel import Session, col, select

from app import db
from app.services import cobros, mesa, plano
from app.services.pey.port import PeyPort

TIPO = "mostrador"
IN_QUEUE = ("ABIERTA", "CUENTA_PEDIDA", "COBRANDO", "PARCIAL")  # PAGADA/CERRADA = served, out
READY = ("CUENTA_PEDIDA", "COBRANDO", "PARCIAL")


_SCAN_LOCK = threading.Lock()  # one live turn per customer/place: check + insert is serialized


class MostradorError(Exception):
    def __init__(self, status: int, detail: str):
        self.status, self.detail = status, detail


def _now() -> float:
    return time.time()


def lugar_of(session: Session, negocio_id: int) -> db.LugarT | None:
    return session.exec(
        select(db.LugarT).where(
            db.LugarT.negocio_id == negocio_id,
            db.LugarT.tipo == TIPO,
            db.LugarT.activo == True,
        )
    ).first()


def _rotation_s(negocio: db.NegocioT) -> int | None:
    n = (negocio.config_json or {}).get("mostrador", {}).get("qr_dinamico_s")
    return n if isinstance(n, int) and n > 0 else None


def _code(token: str, slot: int) -> str:
    return hmac.new(mesa._secret(), f"{token}:{slot}".encode(), hashlib.sha256).hexdigest()[:8]


def current_code(session: Session, negocio_id: int) -> dict:
    """What the business screen shows: the static token and, if rotating, the live code."""
    lugar = lugar_of(session, negocio_id)
    letrero = (
        session.exec(
            select(db.LetreroT).where(
                db.LetreroT.lugar_id == lugar.id, db.LetreroT.revocado_en == None
            )
        ).first()
        if lugar
        else None
    )
    if letrero is None:
        raise MostradorError(404, "el negocio no tiene mostrador")
    every = _rotation_s(session.get(db.NegocioT, negocio_id))
    if every is None:
        return {"qr_token": letrero.qr_token, "codigo": None, "expira_en_s": None}
    now = _now()
    slot = int(now // every)
    return {
        "qr_token": letrero.qr_token,
        "codigo": _code(letrero.qr_token, slot),
        "expira_en_s": int((slot + 1) * every - now) or 1,
    }


def crear_mostrador(session: Session, negocio_id: int, *, actor: str) -> db.LugarT:
    """Supported setup: the one counter of a business (idempotent: a second call returns it)."""
    with _SCAN_LOCK:
        lugar = lugar_of(session, negocio_id)
        if lugar is None:
            lugar = plano.crear_lugar(
                session,
                negocio_id,
                {"nombre": "Mostrador", "tipo": TIPO, "x": 0, "y": 0},
                actor=actor,
            )
        return lugar


def _entries(session: Session, lugar_id: int) -> list[tuple[db.SesionT, db.ClienteT]]:
    rows = session.exec(
        select(db.SesionT, db.ClienteT)
        .join(db.ParticipanteT, col(db.ParticipanteT.sesion_id) == col(db.SesionT.id))
        .join(db.ClienteT, col(db.ClienteT.id) == col(db.ParticipanteT.cliente_id))
        .where(db.SesionT.lugar_id == lugar_id, col(db.SesionT.estado).in_(IN_QUEUE))
        .order_by(col(db.SesionT.id))
    ).all()
    # orders ready to charge first, then arrival order (stable sort keeps arrival inside each group)
    today = cobros._local_day(datetime.now(UTC))  # yesterday's turns cannot be charged: out of the queue
    rows = [r for r in rows if r[0].abierta_en and cobros._local_day(r[0].abierta_en) == today]
    return sorted(rows, key=lambda r: r[0].estado not in READY)


def fila(session: Session, negocio_id: int) -> list[dict]:
    lugar = lugar_of(session, negocio_id)
    if lugar is None:
        return []
    return [
        {
            "posicion": i,
            "sesion_id": s.id,
            "nombre": c.nombre_opcional or "Cliente",
            "listo": s.estado in READY,
            "estado": s.estado,
        }
        for i, (s, c) in enumerate(_entries(session, lugar.id), start=1)
    ]


def verificar_cliente(session: Session, phone: str, nickname: str | None) -> db.ClienteT:
    """Phone check of the QR/OTP entry: the customer, verified, with no table session joined."""
    cliente = session.exec(select(db.ClienteT).where(db.ClienteT.telefono_e164 == phone)).first()
    if cliente is None:
        cliente = db.ClienteT(telefono_e164=phone)
        session.add(cliente)
    nickname = (nickname or "").strip()[:40]
    if nickname:
        cliente.nombre_opcional = nickname
    if cliente.verificado_en is None:
        cliente.verificado_en = datetime.now(UTC)
    session.commit()
    return cliente


def scan(session: Session, letrero: db.LetreroT, cliente_id: int, codigo: str | None) -> dict:
    lugar = session.get(db.LugarT, letrero.lugar_id)
    if lugar.tipo != TIPO or not lugar.activo:
        raise MostradorError(404, "no es un mostrador")
    negocio = session.get(db.NegocioT, lugar.negocio_id)
    every = _rotation_s(negocio)
    if every is not None:
        slot = int(_now() // every)
        if (
            not codigo
            or not codigo.isascii()
            or not hmac.compare_digest(codigo, _code(letrero.qr_token, slot))
        ):
            raise MostradorError(410, "el código del mostrador expiró, escanea de nuevo")
    cliente = session.get(db.ClienteT, cliente_id)
    if cliente is None or cliente.verificado_en is None:
        raise MostradorError(401, "verifica tu número para entrar a la fila")
    with _SCAN_LOCK:
        mine = next((s for s, c in _entries(session, lugar.id) if c.id == cliente.id), None)
        if mine is None:
            mine = db.SesionT(lugar_id=lugar.id, abierta_en=datetime.now(UTC))
            session.add(mine)
            session.flush()
            session.add(db.ParticipanteT(sesion_id=mine.id, cliente_id=cliente.id))
            session.commit()
    posicion = next(f["posicion"] for f in fila(session, lugar.negocio_id) if f["sesion_id"] == mine.id)
    return {
        "sesion_id": mine.id,
        "posicion": posicion,
        "mensaje": f"Eres el #{posicion}",
        "negocio": negocio.nombre,
    }


def cobrar_turno(
    session: Session, negocio_id: int, sesion_id: int, pey: PeyPort
) -> cobros.Result:
    lugar = lugar_of(session, negocio_id)
    sesion = session.get(db.SesionT, sesion_id)
    if lugar is None or sesion is None or sesion.lugar_id != lugar.id:
        raise MostradorError(404, "turno no encontrado")
    if sesion.estado == "ABIERTA":
        sesion.estado = "CUENTA_PEDIDA"
        sesion.cuenta_pedida_en = datetime.now(UTC)
        session.add(sesion)
        session.commit()
    try:
        return cobros.charge_session(session, sesion_id, pey, None)
    except cobros.CobroRefused as e:
        raise MostradorError(e.status, e.detail)
