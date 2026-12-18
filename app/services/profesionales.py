"""APY-098: professional per service, commission % per professional and tip attribution.

Money is integer cents; the local day is Mexico City's. Every figure is computed from the cobros,
the ledger (movimiento cobro_pagado) and the cargos they point to, so it can be reproduced by a query.
Rules are in the test module's docstring."""

from collections import defaultdict
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlmodel import Field, Session, SQLModel, select

from app import db

TZ = ZoneInfo("America/Mexico_City")


class CargoProfesionalT(SQLModel, table=True):
    """Which professional performed a cargo (one per cargo; re-tagging replaces it)."""

    __tablename__ = "cargo_profesional"
    cargo_id: int = Field(default=None, primary_key=True, foreign_key="cargo.id")
    personal_id: int = Field(foreign_key="personal.id", index=True)
    negocio_id: int = Field(foreign_key="negocio.id", index=True)


class ComisionT(SQLModel, table=True):
    """Commission percentage (0..100) of one professional."""

    __tablename__ = "comision_profesional"
    personal_id: int = Field(default=None, primary_key=True, foreign_key="personal.id")
    negocio_id: int = Field(foreign_key="negocio.id", index=True)
    porcentaje: int = 0


class ProfesionalRefused(Exception):
    def __init__(self, status: int, detail: str):
        self.status, self.detail = status, detail


def _aware(value: datetime) -> datetime:
    """SQLite returns naive datetimes; the stored instants are UTC."""
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _bounds(fecha: date) -> tuple[datetime, datetime]:
    def utc(d: date) -> datetime:
        return datetime.combine(d, time.min, TZ).astimezone(UTC)

    return utc(fecha), utc(fecha + timedelta(days=1))


def negocio_de_cargo(session: Session, cargo_id: int) -> int | None:
    cargo = session.get(db.CargoT, cargo_id)
    if cargo is None:
        return None
    sesion = session.get(db.SesionT, cargo.sesion_id)
    lugar = session.get(db.LugarT, sesion.lugar_id) if sesion else None
    return lugar.negocio_id if lugar else None


def negocio_de_personal(session: Session, personal_id: int) -> int | None:
    persona = session.get(db.PersonalT, personal_id)
    return persona.negocio_id if persona else None


def tag_cargo(session: Session, negocio_id: int, cargo_id: int, personal_id: int) -> None:
    """Records who performed the cargo. Caller commits."""
    if negocio_de_cargo(session, cargo_id) != negocio_id:
        raise ProfesionalRefused(403, "negocio ajeno")
    if negocio_de_personal(session, personal_id) != negocio_id:
        raise ProfesionalRefused(400, "profesional de otro negocio")
    link = session.get(CargoProfesionalT, cargo_id)
    if link is None:
        session.add(CargoProfesionalT(cargo_id=cargo_id, personal_id=personal_id, negocio_id=negocio_id))
    else:
        link.personal_id = personal_id
        session.add(link)


def set_comision(session: Session, negocio_id: int, personal_id: int, porcentaje: int) -> None:
    """Sets the commission %. Caller commits."""
    if not 0 <= porcentaje <= 100:
        raise ProfesionalRefused(422, "porcentaje entre 0 y 100")
    owner = negocio_de_personal(session, personal_id)
    if owner is None:
        raise ProfesionalRefused(404, "profesional no encontrado")
    if owner != negocio_id:
        raise ProfesionalRefused(403, "negocio ajeno")
    row = session.get(ComisionT, personal_id)
    if row is None:
        session.add(ComisionT(personal_id=personal_id, negocio_id=negocio_id, porcentaje=porcentaje))
    else:
        row.porcentaje = porcentaje
        session.add(row)


def comisiones(session: Session, negocio_id: int, fecha: date) -> dict:
    """Commission and tips per professional for one local day of one business.

    - tip of a cobro = ledger received - cobro.monto (never below 0), split among the professionals
      of its session by their services' value; no professional -> sin asignar.
    - commission: sessions PAGADA whose last PAGADO cobro is on `fecha`; each non-cancelled tagged
      cargo earns floor(value * porcentaje / 100).
    """
    desde, hasta = _bounds(fecha)
    cobros = list(
        session.exec(
            select(db.CobroT)
            .join(db.SesionT, db.SesionT.id == db.CobroT.sesion_id)
            .join(db.LugarT, db.LugarT.id == db.SesionT.lugar_id)
            .where(
                db.LugarT.negocio_id == negocio_id,
                db.CobroT.estado == "PAGADO",
                db.CobroT.pagado_en >= desde,
                db.CobroT.pagado_en < hasta,
            )
            .order_by(db.CobroT.id)
        )
    )
    cobrado: dict[int, int] = defaultdict(int)
    if cobros:
        for cobro_id, monto in session.exec(
            select(db.MovimientoT.cobro_id, db.MovimientoT.monto).where(
                db.MovimientoT.cobro_id.in_([c.id for c in cobros]),
                db.MovimientoT.tipo == "cobro_pagado",
            )
        ):
            cobrado[cobro_id] += monto

    # A session counts for commission on the local day of its last PAGADO cobro, once PAGADA.
    sesiones_dia = sorted({c.sesion_id for c in cobros})
    contadas: set[int] = set()
    if sesiones_dia:
        ultimo: dict[int, datetime] = {}
        for c in session.exec(
            select(db.CobroT).where(db.CobroT.sesion_id.in_(sesiones_dia), db.CobroT.estado == "PAGADO")
        ):
            if c.pagado_en is not None and (c.sesion_id not in ultimo or _aware(c.pagado_en) > ultimo[c.sesion_id]):
                ultimo[c.sesion_id] = _aware(c.pagado_en)
        for s in session.exec(select(db.SesionT).where(db.SesionT.id.in_(sesiones_dia))):
            if s.estado == "PAGADA" and ultimo.get(s.id) and ultimo[s.id].astimezone(TZ).date() == fecha:
                contadas.add(s.id)

    # Tagged, non-cancelled cargos of every session involved; value = cantidad * frozen price.
    sesiones_todas = sorted(set(sesiones_dia) | contadas)
    valor: dict[int, dict[int, int]] = defaultdict(lambda: defaultdict(int))
    base: dict[int, int] = defaultdict(int)
    comision: dict[int, int] = defaultdict(int)
    pcts = {
        c.personal_id: c.porcentaje
        for c in session.exec(select(ComisionT).where(ComisionT.negocio_id == negocio_id))
    }
    if sesiones_todas:
        filas = session.exec(
            select(db.CargoT, CargoProfesionalT.personal_id)
            .join(CargoProfesionalT, CargoProfesionalT.cargo_id == db.CargoT.id)
            .where(db.CargoT.sesion_id.in_(sesiones_todas), db.CargoT.cancelado_en.is_(None))
        ).all()
        for cargo, pid in filas:
            importe = cargo.cantidad * cargo.precio_unitario_congelado
            valor[cargo.sesion_id][pid] += importe
            if cargo.sesion_id in contadas:
                base[pid] += importe
                comision[pid] += importe * pcts.get(pid, 0) // 100

    propina: dict[int, int] = defaultdict(int)
    sin_asignar = 0
    for c in cobros:
        tip = max(0, cobrado[c.id] - c.monto)
        if not tip:
            continue
        partes = {pid: v for pid, v in valor.get(c.sesion_id, {}).items() if v > 0}
        total = sum(partes.values())
        if not total:
            sin_asignar += tip
            continue
        dado = 0
        for pid in sorted(partes):
            parte = tip * partes[pid] // total
            propina[pid] += parte
            dado += parte
        propina[min(partes)] += tip - dado  # remainder to the lowest personal id

    nombres = {p.id: p.nombre for p in session.exec(select(db.PersonalT).where(db.PersonalT.negocio_id == negocio_id))}
    filas_out = [
        {
            "personal_id": pid,
            "nombre": nombres.get(pid, f"Profesional {pid}"),
            "porcentaje": pcts.get(pid, 0),
            "base_cents": base[pid],
            "comision_cents": comision[pid],
            "propina_cents": propina[pid],
        }
        for pid in sorted(set(base) | set(comision) | set(propina))
        if pid in nombres
    ]
    return {"fecha": fecha.isoformat(), "profesionales": filas_out, "propinas_sin_asignar_cents": sin_asignar}
