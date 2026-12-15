"""APY-097: taller. A bay session holds one quote (cotización). The customer approves it from
their page: approval charges the deposit; the final charge is total - deposit. Staff attach
evidence photos per session; they are deleted after RETENCION_DIAS (retention rule).

Amounts are cents. Charges go through pey (cobros._charge_one) with a fixed idempotency key per
stage, so a retry never creates a second deposit or final charge."""

import base64
import binascii
from datetime import UTC, datetime, timedelta

from sqlmodel import Column, Field, LargeBinary, Session, SQLModel, select

from app import db
from app.schemas import Cobro
from app.services import cobros
from app.services.pey.port import PeyPort

MAX_FOTO_BYTES = 5_000_000
RETENCION_DIAS = 90
MAX_ITEMS = 50
IMAGE_MAGIC = {
    "image/png": b"\x89PNG\r\n\x1a\n",
    "image/jpeg": b"\xff\xd8\xff",
}


class TallerError(Exception):
    def __init__(self, status: int, detail: str):
        self.status, self.detail = status, detail


class CotizacionT(SQLModel, table=True):
    __tablename__ = "taller_cotizacion"
    sesion_id: int = Field(foreign_key="sesion.id", primary_key=True)
    items: list = Field(default_factory=list, sa_column=db.Column(db.JSON))
    anticipo_pct: int
    estado: str = "PENDIENTE"  # PENDIENTE | APROBADA | LIQUIDADA
    participante_id: int | None = Field(default=None, foreign_key="participante.id")
    anticipo_cobro_id: int | None = Field(default=None, foreign_key="cobro.id")
    final_cobro_id: int | None = Field(default=None, foreign_key="cobro.id")
    creada_en: datetime = Field(default_factory=lambda: datetime.now(UTC))


class EvidenciaT(SQLModel, table=True):
    __tablename__ = "taller_evidencia"
    id: int | None = Field(default=None, primary_key=True)
    sesion_id: int = Field(foreign_key="sesion.id", index=True)
    tipo: str
    nota: str | None = None
    contenido: bytes = Field(sa_column=Column(LargeBinary))
    creada_en: datetime = Field(default_factory=lambda: datetime.now(UTC))


def _sesion_of(session: Session, negocio_id: int, sesion_id: int) -> db.SesionT:
    """The session, only if its place belongs to this business (else a plain 404)."""
    sesion = session.get(db.SesionT, sesion_id)
    lugar = session.get(db.LugarT, sesion.lugar_id) if sesion else None
    if sesion is None or lugar is None or lugar.negocio_id != negocio_id:
        raise TallerError(404, "sesión no encontrada")
    return sesion


def _total(cot: CotizacionT) -> int:
    return sum(i["monto"] for i in cot.items)


def _anticipo(cot: CotizacionT) -> int:
    return _total(cot) * cot.anticipo_pct // 100


def _get(session: Session, sesion_id: int) -> CotizacionT:
    cot = session.get(CotizacionT, sesion_id)
    if cot is None:
        raise TallerError(404, "esta sesión no tiene cotización")
    return cot


def crear_cotizacion(
    session: Session, negocio_id: int, sesion_id: int, items: list[dict], anticipo_pct: int
) -> CotizacionT:
    _sesion_of(session, negocio_id, sesion_id)
    if not items or len(items) > MAX_ITEMS:
        raise TallerError(422, "la cotización necesita entre 1 y 50 conceptos")
    if not 1 <= anticipo_pct <= 100:
        raise TallerError(422, "el anticipo va de 1 a 100 %")
    clean = []
    for i in items:
        concepto = str(i.get("concepto", "")).strip()[:120]
        monto = i.get("monto")
        if not concepto or not isinstance(monto, int) or isinstance(monto, bool) or monto <= 0:
            raise TallerError(422, "cada concepto necesita nombre y un monto positivo")
        clean.append({"concepto": concepto, "monto": monto, "urgente": bool(i.get("urgente"))})
    cot = session.get(CotizacionT, sesion_id)
    if cot is not None and cot.estado != "PENDIENTE":
        raise TallerError(409, "la cotización ya fue aprobada")
    if cot is None:
        cot = CotizacionT(sesion_id=sesion_id, items=clean, anticipo_pct=anticipo_pct)
    cot.items, cot.anticipo_pct = clean, anticipo_pct
    session.add(cot)
    session.commit()
    session.refresh(cot)
    return cot


def ver(session: Session, sesion_id: int) -> dict:
    cot = _get(session, sesion_id)
    total, anticipo = _total(cot), _anticipo(cot)
    return {
        "sesion_id": sesion_id,
        "items": cot.items,
        "urgentes": [i for i in cot.items if i["urgente"]],
        "total": total,
        "anticipo_pct": cot.anticipo_pct,
        "anticipo": anticipo,
        "restante": total - anticipo,
        "estado": cot.estado,
        "demo_data": True,
    }


def _charge(
    session: Session, cot: CotizacionT, pey: PeyPort, etapa: str, monto: int
) -> dict:
    participante = session.get(db.ParticipanteT, cot.participante_id)
    cliente = session.get(db.ClienteT, participante.cliente_id)
    key = f"taller-{cot.sesion_id}-{etapa}"
    cobro, _uncertain = cobros._charge_one_ex(pey, key, monto, cliente.telefono_e164)
    if cobro is None:
        raise TallerError(502, "pey no pudo crear el cobro")
    cobro.sesion_id, cobro.participante_id = cot.sesion_id, participante.id
    session.add(cobro)
    session.commit()
    session.refresh(cobro)
    return Cobro.model_validate(cobro.model_dump()).model_dump(mode="json")


def aprobar(session: Session, sesion_id: int, participante: db.ParticipanteT, pey: PeyPort) -> dict:
    """The customer approves: charges the deposit once (a repeat returns the same charge)."""
    cot = _get(session, sesion_id)
    if cot.estado != "PENDIENTE":
        previo = session.get(db.CobroT, cot.anticipo_cobro_id)
        return {**ver(session, sesion_id), "cobro": Cobro.model_validate(previo.model_dump()).model_dump(mode="json")}
    cliente = session.get(db.ClienteT, participante.cliente_id)
    if cliente is None or cliente.verificado_en is None:
        raise TallerError(422, "verifica tu teléfono antes de aprobar")
    cot.participante_id = participante.id
    cobro = _charge(session, cot, pey, "anticipo", _anticipo(cot))
    cot.estado, cot.anticipo_cobro_id = "APROBADA", cobro["id"]
    session.add(cot)
    session.commit()
    return {**ver(session, sesion_id), "cobro": cobro}


def cobrar_final(
    session: Session, negocio_id: int, sesion_id: int, pey: PeyPort
) -> dict:
    """Staff: charges total - deposit to the customer who approved. Only once."""
    _sesion_of(session, negocio_id, sesion_id)
    cot = _get(session, sesion_id)
    if cot.estado != "APROBADA":
        raise TallerError(409, "el cliente aún no aprueba la cotización"
                          if cot.estado == "PENDIENTE" else "el saldo ya fue cobrado")
    restante = _total(cot) - _anticipo(cot)
    if restante <= 0:
        raise TallerError(409, "no queda saldo por cobrar")
    cobro = _charge(session, cot, pey, "final", restante)
    cot.estado, cot.final_cobro_id = "LIQUIDADA", cobro["id"]
    session.add(cot)
    session.commit()
    return {**ver(session, sesion_id), "cobro": cobro}


def adjuntar_evidencia(
    session: Session, negocio_id: int, sesion_id: int, contenido_b64: str, tipo: str, nota: str | None
) -> EvidenciaT:
    _sesion_of(session, negocio_id, sesion_id)
    magic = IMAGE_MAGIC.get(tipo)
    if magic is None:
        raise TallerError(422, "solo se aceptan fotos PNG o JPEG")
    if len(contenido_b64) > MAX_FOTO_BYTES * 4 // 3 + 8:
        raise TallerError(413, "la foto pesa demasiado")
    try:
        raw = base64.b64decode(contenido_b64, validate=True)
    except (binascii.Error, ValueError):
        raise TallerError(422, "la foto no es válida") from None
    if len(raw) > MAX_FOTO_BYTES:
        raise TallerError(413, "la foto pesa demasiado")
    if not raw.startswith(magic):
        raise TallerError(422, "el archivo no es una foto del tipo indicado")
    foto = EvidenciaT(sesion_id=sesion_id, tipo=tipo, nota=(nota or "").strip()[:200] or None, contenido=raw)
    session.add(foto)
    session.commit()
    session.refresh(foto)
    return foto


def listar_evidencia(session: Session, negocio_id: int, sesion_id: int) -> list[dict]:
    _sesion_of(session, negocio_id, sesion_id)
    rows = session.exec(
        select(EvidenciaT).where(EvidenciaT.sesion_id == sesion_id).order_by(EvidenciaT.id)
    )
    return [{"id": f.id, "tipo": f.tipo, "nota": f.nota, "creada_en": f.creada_en} for f in rows]


def evidencia(session: Session, negocio_id: int, foto_id: int) -> EvidenciaT:
    foto = session.get(EvidenciaT, foto_id)
    if foto is None:
        raise TallerError(404, "foto no encontrada")
    _sesion_of(session, negocio_id, foto.sesion_id)
    return foto


def purgar_evidencia(session: Session, ahora: datetime | None = None) -> int:
    """Retention rule: delete photos older than RETENCION_DIAS. Returns how many."""
    limite = (ahora or datetime.now(UTC)) - timedelta(days=RETENCION_DIAS)
    viejas = [
        f
        for f in session.exec(select(EvidenciaT))
        if (f.creada_en if f.creada_en.tzinfo else f.creada_en.replace(tzinfo=UTC)) < limite
    ]
    for f in viejas:
        session.delete(f)
    session.commit()
    return len(viejas)
