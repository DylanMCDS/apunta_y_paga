"""APY-049: participant approval rules (idea §6.3, §14).

The first participant is the host (`anfitrion_cliente_id`). When the negocio config has
`requiere_aprobacion`, later joiners are `pendiente` until the host decides, or staff does after 60 s.
Only `activo` participants can be charged (cobros.charge_session filters on it).
"""

import threading
from datetime import UTC, datetime, timedelta

from sqlmodel import Session, col, select

from app import db
from app.services import auditoria, mesa

STAFF_WAIT = timedelta(seconds=60)
_JOIN_LOCK = threading.Lock()  # serializes host assignment and participant creation (one process)


class Refused(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


def _now() -> datetime:
    return datetime.now(UTC)


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _negocio_id(session: Session, sesion: db.SesionT) -> int:
    return session.get(db.LugarT, sesion.lugar_id).negocio_id


def _sesion(session: Session, sesion_id: int) -> db.SesionT:
    sesion = session.get(db.SesionT, sesion_id)
    if sesion is None:
        raise Refused(404, "Sesión no encontrada")
    return sesion


def _publish(session: Session, sesion: db.SesionT, tipo: str, participante: db.ParticipanteT) -> None:
    negocio_id = _negocio_id(session, sesion)
    for topic in (f"negocio:{negocio_id}", f"sesion:{sesion.id}"):
        mesa._publish(
            topic,
            {
                "tipo": tipo,
                "topic": topic,
                "sesion_id": sesion.id,
                "estado": sesion.estado,
                "detalle": {
                    "participante_id": participante.id,
                    "estado": participante.estado,
                    "nombre": _nombre(session, participante),
                },
            },
        )


def _nombre(session: Session, participante: db.ParticipanteT) -> str | None:
    cliente = session.get(db.ClienteT, participante.cliente_id)
    return cliente.nombre_opcional if cliente else None


def listar(session: Session, sesion_id: int, cliente_id: int | None, staff_negocio_id: int | None) -> dict:
    """Active participants (host included) and same-negocio staff may read; everyone else gets 403."""
    sesion = _sesion(session, sesion_id)
    _ensure_host(session, sesion)
    negocio_id = _negocio_id(session, sesion)
    me = None if cliente_id is None else mesa.participante_of(session, sesion.id, cliente_id)
    if me is not None and me.estado != "activo":
        me = None
    if me is None and staff_negocio_id != negocio_id:
        raise Refused(403, "Solo la mesa o el personal ven la lista")
    rows = session.exec(
        select(db.ParticipanteT).where(db.ParticipanteT.sesion_id == sesion.id).order_by(col(db.ParticipanteT.id))
    ).all()
    out = []
    for row in rows:
        since = _pending_since(session, row, negocio_id) if row.estado == "pendiente" else None
        es_anfitrion = row.cliente_id == sesion.anfitrion_cliente_id
        out.append(
            {
                "participante_id": row.id,
                "nombre": _nombre(session, row),
                "estado": row.estado,
                "es_host": es_anfitrion,  # APY-132 name, kept for its consumers
                "es_anfitrion": es_anfitrion,
                "pendiente_desde": int(since.timestamp()) if since else None,
            }
        )
    return {
        "participantes": out,
        "participante_id": me.id if me else None,
        "es_anfitrion": _is_host(session, sesion, cliente_id),
    }


def _ensure_host(session: Session, sesion: db.SesionT) -> None:
    """The earliest participant is the host, also for sessions opened by the OTP join."""
    if sesion.anfitrion_cliente_id is not None:
        return
    first = session.exec(
        select(db.ParticipanteT)
        .where(db.ParticipanteT.sesion_id == sesion.id, db.ParticipanteT.estado == "activo")
        .order_by(col(db.ParticipanteT.id))
    ).first()
    if first is not None:
        sesion.anfitrion_cliente_id = first.cliente_id
        session.add(sesion)


def _admit(session: Session, sesion: db.SesionT, cliente_id: int) -> tuple[db.ParticipanteT, bool]:
    """Add the participant under the approval rules. The caller holds _JOIN_LOCK and commits."""
    session.refresh(sesion)
    _ensure_host(session, sesion)
    existing = mesa.participante_of(session, sesion.id, cliente_id)
    if existing is not None:
        return existing, False
    negocio = session.get(db.NegocioT, _negocio_id(session, sesion))
    if sesion.anfitrion_cliente_id is None:
        sesion.anfitrion_cliente_id = cliente_id
        session.add(sesion)
        estado = "activo"
    elif (negocio.config_json or {}).get("requiere_aprobacion"):
        estado = "pendiente"
    else:
        estado = "activo"
    participante = db.ParticipanteT(sesion_id=sesion.id, cliente_id=cliente_id, estado=estado)
    session.add(participante)
    session.flush()
    if estado == "pendiente":
        auditoria.registrar(
            session,
            negocio.id,
            f"cliente:{cliente_id}",
            "participante_pendiente",
            {"sesion_id": sesion.id, "participante_id": participante.id},
        )
    return participante, True


def _announce(session: Session, sesion: db.SesionT, participante: db.ParticipanteT) -> None:
    if participante.estado == "pendiente":
        _publish(session, sesion, "participante_pendiente", participante)
    else:
        _announce_joined(session, sesion, participante)


def _announce_joined(session: Session, sesion: db.SesionT, participante: db.ParticipanteT) -> None:
    lugar = session.get(db.LugarT, sesion.lugar_id)
    topic = f"negocio:{lugar.negocio_id}"
    mesa._publish(
        topic,
        {
            "tipo": "participante_unido",
            "topic": topic,
            "sesion_id": sesion.id,
            "estado": sesion.estado,
            "detalle": {
                "lugar_id": lugar.id,
                "participante_id": participante.id,
                "nombre": _nombre(session, participante),
            },
        },
    )


def unirse(session: Session, sesion_id: int, cliente_id: int) -> db.ParticipanteT:
    sesion = _sesion(session, sesion_id)
    cliente = session.get(db.ClienteT, cliente_id)
    if cliente is None or cliente.verificado_en is None:
        raise Refused(401, "Verifica tu teléfono primero")
    if sesion.estado != "ABIERTA":
        raise Refused(409, "La mesa ya no recibe participantes")
    with _JOIN_LOCK:
        participante, created = _admit(session, sesion, cliente_id)
        session.commit()
    if created:
        _announce(session, sesion, participante)
    return participante


def join_by_phone(
    session: Session, lugar_id: int, phone: str, nickname: str | None = None
) -> tuple[db.ClienteT, db.ParticipanteT]:
    """Shared admission for the QR+OTP and WhatsApp entry points: one lock covers the
    session lookup/creation and the host assignment, so a table keeps one open session."""
    with _JOIN_LOCK:
        cliente = session.exec(
            select(db.ClienteT).where(db.ClienteT.telefono_e164 == phone)
        ).first()
        if cliente is None:
            cliente = db.ClienteT(telefono_e164=phone)
            session.add(cliente)
        if cliente.verificado_en is None:
            cliente.verificado_en = _now()
        nickname = (nickname or "").strip()[:40]
        if nickname:  # saved before the event, so it carries the name
            cliente.nombre_opcional = nickname
        sesion = mesa.open_sesion(session, lugar_id)
        if sesion is None:
            sesion = db.SesionT(lugar_id=lugar_id, abierta_en=_now())
            session.add(sesion)
        session.flush()
        participante, created = _admit(session, sesion, cliente.id)
        session.commit()
    if created:
        _announce(session, sesion, participante)
    return cliente, participante


def _join_with_approval(
    session: Session, letrero: db.LetreroT, phone: str, nickname: str | None = None
) -> tuple[db.ClienteT, db.ParticipanteT]:
    """mesa.join (QR + OTP entry point) under the same approval rules as unirse."""
    return join_by_phone(session, letrero.lugar_id, phone, nickname)


# mesa.py is not in this task's Paths: the QR/OTP join is routed through the approval rules here.
mesa.join = _join_with_approval


def _pending_since(session: Session, participante: db.ParticipanteT, negocio_id: int) -> datetime | None:
    rows = session.exec(
        select(db.AuditoriaT)
        .where(db.AuditoriaT.negocio_id == negocio_id, db.AuditoriaT.accion == "participante_pendiente")
        .order_by(col(db.AuditoriaT.id).desc())
    ).all()
    for row in rows:
        if row.detalle.get("participante_id") == participante.id:
            return _aware(row.creado_en)
    return None


def _is_host(session: Session, sesion: db.SesionT, cliente_id: int | None) -> bool:
    if cliente_id is None or sesion.anfitrion_cliente_id != cliente_id:
        return False
    host = mesa.participante_of(session, sesion.id, cliente_id)
    return host is not None and host.estado == "activo"


def _target(session: Session, sesion: db.SesionT, participante_id: int) -> db.ParticipanteT:
    participante = session.get(db.ParticipanteT, participante_id)
    if participante is None or participante.sesion_id != sesion.id:
        raise Refused(404, "Participante no encontrado")
    return participante


def decidir(
    session: Session,
    sesion_id: int,
    participante_id: int,
    aprobar: bool,
    cliente_id: int | None,
    staff_negocio_id: int | None,
) -> db.ParticipanteT:
    """Host decides at once; staff of the same negocio only after 60 s of waiting."""
    sesion = _sesion(session, sesion_id)
    _ensure_host(session, sesion)
    participante = _target(session, sesion, participante_id)
    negocio_id = _negocio_id(session, sesion)
    host = _is_host(session, sesion, cliente_id)
    staff = staff_negocio_id == negocio_id
    if not host and not staff:
        raise Refused(403, "Solo el anfitrión o el personal pueden decidir")
    if participante.estado != "pendiente":
        raise Refused(409, "El participante ya no está pendiente")
    if not host:
        since = _pending_since(session, participante, negocio_id)
        if since is None or _now() - since < STAFF_WAIT:
            raise Refused(409, "El anfitrión tiene 60 s para decidir")
    participante.estado = "activo" if aprobar else "rechazado"
    if aprobar and host:
        participante.aprobado_por = cliente_id
    session.add(participante)
    auditoria.registrar(
        session,
        negocio_id,
        f"cliente:{cliente_id}" if host else "personal",
        "participante_aprobado" if aprobar else "participante_rechazado",
        {"sesion_id": sesion.id, "participante_id": participante.id},
    )
    session.commit()
    _publish(session, sesion, "participante_aprobado" if aprobar else "participante_rechazado", participante)
    return participante


def remover(
    session: Session,
    sesion_id: int,
    participante_id: int,
    cliente_id: int | None,
    staff_negocio_id: int | None,
) -> db.ParticipanteT:
    sesion = _sesion(session, sesion_id)
    _ensure_host(session, sesion)
    participante = _target(session, sesion, participante_id)
    negocio_id = _negocio_id(session, sesion)
    host = _is_host(session, sesion, cliente_id)
    if not host and staff_negocio_id != negocio_id:
        raise Refused(403, "Solo el anfitrión o el personal pueden remover")
    if participante.cliente_id == sesion.anfitrion_cliente_id:
        raise Refused(409, "El anfitrión no se puede remover")
    if participante.estado in ("removido", "rechazado"):
        raise Refused(409, "El participante ya fue removido")
    participante.estado = "removido"
    session.add(participante)
    auditoria.registrar(
        session,
        negocio_id,
        f"cliente:{cliente_id}" if host else "personal",
        "participante_removido",
        {"sesion_id": sesion.id, "participante_id": participante.id},
    )
    session.commit()
    _publish(session, sesion, "participante_removido", participante)
    return participante
