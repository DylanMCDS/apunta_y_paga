"""APY-091: "corte" over WhatsApp. On demand from the owner's or a manager's number, and sent by
itself after the closing hour when the business asked for it (config_json: corte_whatsapp, corte_hora)."""

import re
from datetime import UTC, date, datetime

from sqlmodel import Session, select

from app import db
from app.services import auditoria, reportes
from app.services.staff_auth import MANAGERS, normalize_phone
from app.services.whatsapp.commands import Command, Context

CIERRE_DEFAULT = "22:00"
AUDIT = "corte.enviado"


def _personal(session: Session, telefono: str) -> db.PersonalT | None:
    clave = normalize_phone(telefono)
    for p in session.exec(select(db.PersonalT).where(db.PersonalT.activo.is_(True))):
        if p.telefono and clave and normalize_phone(p.telefono) == clave:
            return p
    return None


def responder(session: Session, telefono: str, texto: str, ahora: datetime | None = None) -> str | None:
    """The corte for today when a manager asks for it; None when this is not a corte request
    from staff (so the bot can carry on with its other replies)."""
    if "corte" not in set(re.findall(r"\w+", texto.lower())):
        return None
    personal = _personal(session, telefono)
    if personal is None:
        return None
    if personal.rol not in MANAGERS:
        return "El corte es solo para el dueño o el encargado."
    negocio = session.get(db.NegocioT, personal.negocio_id)
    return reportes.resumen(reportes.corte(session, negocio.id, reportes.hoy(ahora)), negocio.nombre)


def enviar_cierre(session: Session, whatsapp, negocio_id: int, fecha: date) -> int:
    """Send that day's corte to the business's managers, once per day. Returns messages sent."""
    negocio = session.get(db.NegocioT, negocio_id)
    if negocio is None or not (negocio.config_json or {}).get("corte_whatsapp"):
        return 0
    enviados = session.exec(
        select(db.AuditoriaT).where(db.AuditoriaT.negocio_id == negocio_id, db.AuditoriaT.accion == AUDIT)
    ).all()
    if any(a.detalle.get("fecha") == fecha.isoformat() for a in enviados):
        return 0
    texto = reportes.resumen(reportes.corte(session, negocio_id, fecha), negocio.nombre)
    destinos = [
        p.telefono
        for p in session.exec(
            select(db.PersonalT).where(db.PersonalT.negocio_id == negocio_id, db.PersonalT.activo.is_(True))
        )
        if p.rol in MANAGERS and p.telefono
    ]
    for telefono in destinos:
        whatsapp.send_message(telefono, texto)
    if destinos:
        auditoria.registrar(session, negocio_id, "sistema", AUDIT, {"fecha": fecha.isoformat(), "destinos": len(destinos)})
        session.commit()
    return len(destinos)


def enviar_cierres_vencidos(session: Session, whatsapp, ahora: datetime | None = None) -> int:
    """The periodic job: every business past its closing hour that has not been sent today's corte."""
    ahora = ahora or datetime.now(UTC)
    local = ahora.astimezone(reportes.TZ)
    total = 0
    for negocio in session.exec(select(db.NegocioT)).all():
        cfg = negocio.config_json or {}
        hora = str(cfg.get("corte_hora") or CIERRE_DEFAULT)
        if cfg.get("corte_whatsapp") and local.strftime("%H:%M") >= hora:
            total += enviar_cierre(session, whatsapp, negocio.id, local.date())
    return total


def handler(ctx: Context) -> str:
    return responder(ctx.session, ctx.telefono, ctx.texto) or "El corte es solo para el dueño o el encargado."


COMMAND = Command(words=("corte",), priority=4, handler=handler)
