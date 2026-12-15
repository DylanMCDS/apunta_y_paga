"""APY-092: opt-in history per business ("cuánto gasté", "mis tickets") and loyalty rewards
(IDEA §6.8, §10, §16.4). Nothing is kept for a client who did not say yes, and a client only
ever reads their own data."""

from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

from sqlmodel import Session, select

from app import db
from app.services import auditoria

TZ = ZoneInfo("America/Mexico_City")
AUDIT_VISITA = "historial.visita"


def money(cents: int) -> str:
    return f"${cents / 100:,.2f}"


def _fila(session: Session, cliente_id: int, negocio_id: int) -> db.ClienteNegocioT | None:
    return session.exec(
        select(db.ClienteNegocioT).where(
            db.ClienteNegocioT.cliente_id == cliente_id, db.ClienteNegocioT.negocio_id == negocio_id
        )
    ).first()


def acepta(session: Session, cliente_id: int, negocio_id: int) -> bool:
    fila = _fila(session, cliente_id, negocio_id)
    return fila is not None and fila.acepta_historial


def consentir(session: Session, cliente_id: int, negocio_id: int, acepta: bool = True) -> None:
    """Record the client's choice for this business; saying no keeps no visits."""
    fila = _fila(session, cliente_id, negocio_id)
    if fila is None:
        fila = db.ClienteNegocioT(cliente_id=cliente_id, negocio_id=negocio_id)
    fila.acepta_historial = acepta
    if not acepta:
        fila.visitas, fila.ultima_visita = 0, None
    session.add(fila)
    session.commit()


# --- loyalty rule ----------------------------------------------------------------------------


def regla(negocio: db.NegocioT) -> dict | None:
    """{"cada": N, "recompensa": text} when the business set a valid one."""
    cfg = (negocio.config_json or {}).get("lealtad") or {}
    cada, premio = cfg.get("cada"), cfg.get("recompensa")
    if isinstance(cada, bool) or not isinstance(cada, int) or cada < 1 or not isinstance(premio, str) or not premio.strip():
        return None
    return {"cada": cada, "recompensa": premio.strip()}


def guardar_regla(session: Session, negocio_id: int, cada: int, recompensa: str) -> dict:
    negocio = session.get(db.NegocioT, negocio_id)
    negocio.config_json = {**(negocio.config_json or {}), "lealtad": {"cada": cada, "recompensa": recompensa.strip()}}
    session.add(negocio)
    session.commit()
    return regla(negocio)


def _mensaje(negocio: db.NegocioT, visitas: int, premio: str) -> str:
    return f"¡Tu {visitas}ª visita en {negocio.nombre}! Recompensa: {premio}."


def anuncio_recompensa(session: Session, cliente_id: int, negocio_id: int) -> str | None:
    """The reward line for the ticket when the client's current visit count earns one."""
    fila = _fila(session, cliente_id, negocio_id)
    negocio = session.get(db.NegocioT, negocio_id)
    r = regla(negocio) if negocio else None
    if fila is None or not fila.acepta_historial or r is None or fila.visitas < 1 or fila.visitas % r["cada"]:
        return None
    return _mensaje(negocio, fila.visitas, r["recompensa"])


def registrar_visita(session: Session, sesion_id: int, ahora: datetime | None = None) -> list[dict]:
    """A finished visit counts once per client, and only for clients who accepted the history.
    Returns the rewards earned by this visit."""
    ahora = ahora or datetime.now(UTC)
    sesion = session.get(db.SesionT, sesion_id)
    if sesion is None:
        return []
    negocio = session.get(db.NegocioT, session.get(db.LugarT, sesion.lugar_id).negocio_id)
    r = regla(negocio)
    pagaron = sorted(
        {
            cid
            for cid in session.exec(
                select(db.ParticipanteT.cliente_id)
                .join(db.CobroT, db.CobroT.participante_id == db.ParticipanteT.id)
                .where(db.ParticipanteT.sesion_id == sesion_id, db.CobroT.estado == "PAGADO")
            )
        }
    )
    contadas = {
        (a.detalle.get("sesion_id"), a.detalle.get("cliente_id"))
        for a in session.exec(
            select(db.AuditoriaT).where(db.AuditoriaT.negocio_id == negocio.id, db.AuditoriaT.accion == AUDIT_VISITA)
        )
    }
    premios = []
    for cliente_id in pagaron:
        fila = _fila(session, cliente_id, negocio.id)
        if fila is None or not fila.acepta_historial or (sesion_id, cliente_id) in contadas:
            continue
        fila.visitas += 1
        fila.ultima_visita = ahora
        session.add(fila)
        auditoria.registrar(session, negocio.id, "sistema", AUDIT_VISITA, {"sesion_id": sesion_id, "cliente_id": cliente_id})
        if r is not None and fila.visitas % r["cada"] == 0:
            premios.append(
                {
                    "cliente_id": cliente_id,
                    "visitas": fila.visitas,
                    "recompensa": r["recompensa"],
                    "mensaje": _mensaje(negocio, fila.visitas, r["recompensa"]),
                }
            )
    session.commit()
    return premios


def proximas_recompensas(session: Session, sesion_id: int) -> list[dict]:
    """For the staff: who at this table earns a reward with the visit they are about to pay."""
    sesion = session.get(db.SesionT, sesion_id)
    if sesion is None:
        return []
    negocio = session.get(db.NegocioT, session.get(db.LugarT, sesion.lugar_id).negocio_id)
    r = regla(negocio)
    if r is None:
        return []
    out = []
    for participante, cliente in session.exec(
        select(db.ParticipanteT, db.ClienteT)
        .join(db.ClienteT, db.ClienteT.id == db.ParticipanteT.cliente_id)
        .where(db.ParticipanteT.sesion_id == sesion_id, db.ParticipanteT.estado == "activo")
        .order_by(db.ParticipanteT.id)
    ):
        fila = _fila(session, cliente.id, negocio.id)
        if fila is None or not fila.acepta_historial or (fila.visitas + 1) % r["cada"]:
            continue
        out.append(
            {
                "participante_id": participante.id,
                "nombre": cliente.nombre_opcional or "Cliente",
                "visitas": fila.visitas + 1,
                "recompensa": _mensaje(negocio, fila.visitas + 1, r["recompensa"]),
            }
        )
    return out


# --- own spending ---------------------------------------------------------------------------


def _pagados(session: Session, cliente_id: int, negocio_id: int):
    """The client's own paid cobros at this business: other people's tickets never match."""
    return (
        select(db.CobroT)
        .join(db.ParticipanteT, db.ParticipanteT.id == db.CobroT.participante_id)
        .join(db.SesionT, db.SesionT.id == db.CobroT.sesion_id)
        .join(db.LugarT, db.LugarT.id == db.SesionT.lugar_id)
        .where(
            db.ParticipanteT.cliente_id == cliente_id,
            db.LugarT.negocio_id == negocio_id,
            db.CobroT.estado == "PAGADO",
        )
    )


def _mes(ahora: datetime) -> tuple[datetime, datetime]:
    local = ahora.astimezone(TZ)
    inicio = datetime(local.year, local.month, 1, tzinfo=TZ)
    siguiente = datetime(local.year + (local.month == 12), local.month % 12 + 1, 1, tzinfo=TZ)
    return inicio.astimezone(UTC), siguiente.astimezone(UTC)


def gastado_mes(session: Session, cliente_id: int, negocio_id: int, ahora: datetime) -> int:
    desde, hasta = _mes(ahora)
    cobros = session.exec(
        _pagados(session, cliente_id, negocio_id).where(db.CobroT.pagado_en >= desde, db.CobroT.pagado_en < hasta)
    ).all()
    return sum(c.monto + c.propina for c in cobros)


def mis_tickets(session: Session, cliente_id: int, negocio_id: int, limite: int = 5) -> list[dict]:
    cobros = session.exec(
        _pagados(session, cliente_id, negocio_id).order_by(db.CobroT.pagado_en.desc(), db.CobroT.id.desc()).limit(limite)
    ).all()
    return [
        {"fecha": _local(c.pagado_en), "total_cents": c.monto + c.propina, "sesion_id": c.sesion_id} for c in cobros
    ]


def _local(cuando: datetime | None) -> date | None:
    if cuando is None:
        return None
    return (cuando if cuando.tzinfo else cuando.replace(tzinfo=UTC)).astimezone(TZ).date()
