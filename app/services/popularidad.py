"""APY-064: popularity engine (idea §8.5). SQL aggregates instead of Redis counters (Redis is optional, APY-068).

`venta_agregada` holds units and income per business, product, local day and hour, recomputed from
non-cancelled cargos. Signals and labels are derived from it. A label is earned by sales, never invented:
the house pick has its own label and a single sale never makes a best seller.
"""

from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlmodel import Field, Session, SQLModel, col, delete, select

from app import db

TZ = ZoneInfo("America/Mexico_City")
M = 10  # smoothing strength: how many "virtual" sales the prior is worth
MIN_VENTAS_TOP = 5  # sales today needed for "Lo más pedido hoy"
MIN_VENTAS_ALZA = 3  # sales today needed for "En aumento"
UMBRAL_ALZA = 0.5  # +50 % vs the same hour band yesterday
MIN_SEMANA = 3.0  # decayed weekly units needed for "Lo más vendido de la semana"
VIDA_MEDIA_DIAS = 3.0  # exponential decay half-life of the weekly signal
VENTANA_DIAS = 14

FUEGO = "🔥 Lo más pedido hoy"
ALZA = "📈 En aumento hoy"
SEMANA = "🗓️ Lo más vendido de la semana"
CASA = "⭐ Recomendado de la casa"
NUEVO = "✨ Nuevo"


class VentaAgregadaT(SQLModel, table=True):
    __tablename__ = "venta_agregada"
    id: int | None = Field(default=None, primary_key=True)
    negocio_id: int = Field(foreign_key="negocio.id", index=True)
    producto_id: int = Field(foreign_key="producto.id")
    fecha: date
    hora: int
    unidades: int
    ingreso: int  # cents


class PopularidadT(SQLModel, table=True):
    __tablename__ = "popularidad"
    negocio_id: int = Field(foreign_key="negocio.id", primary_key=True)
    producto_id: int = Field(foreign_key="producto.id", primary_key=True)
    hoy: int = 0
    ayer: int = 0
    mismo_dia_semana_pasada: int = 0
    semana: float = 0.0
    tendencia: float = 0.0
    participacion: float = 0.0
    etiquetas: list = Field(default_factory=list, sa_column=db.Column(db.JSON))
    calculado_en: datetime | None = None


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def recomputar_agregados(session: Session, negocio_id: int, now: datetime) -> None:
    """Rebuild the window of `venta_agregada` for one business from non-cancelled cargos."""
    desde = (now.astimezone(TZ) - timedelta(days=VENTANA_DIAS)).date()
    filas = session.exec(
        select(db.CargoT, db.SesionT, db.PedidoT.creado_en)
        .join(db.SesionT, col(db.SesionT.id) == col(db.CargoT.sesion_id))
        .join(db.LugarT, col(db.LugarT.id) == col(db.SesionT.lugar_id))
        .join(db.PedidoT, col(db.PedidoT.id) == col(db.CargoT.pedido_id), isouter=True)
        .where(db.LugarT.negocio_id == negocio_id, col(db.CargoT.cancelado_en).is_(None))
    ).all()
    acumulado: dict[tuple[int, date, int], list[int]] = defaultdict(lambda: [0, 0])
    for cargo, sesion, pedido_en in filas:
        # The sale belongs to when it was ordered; a charge with no order falls back to the session opening.
        momento = pedido_en or sesion.abierta_en
        if momento is None:
            continue
        local = _utc(momento).astimezone(TZ)
        if local.date() < desde:
            continue
        celda = acumulado[(cargo.producto_id, local.date(), local.hour)]
        celda[0] += cargo.cantidad
        celda[1] += cargo.cantidad * cargo.precio_unitario_congelado
    session.exec(delete(VentaAgregadaT).where(col(VentaAgregadaT.negocio_id) == negocio_id))
    for (producto_id, fecha, hora), (unidades, ingreso) in acumulado.items():
        session.add(
            VentaAgregadaT(
                negocio_id=negocio_id, producto_id=producto_id, fecha=fecha, hora=hora, unidades=unidades, ingreso=ingreso
            )
        )
    session.commit()


def refrescar_todos(session: Session, now: datetime) -> None:
    """Periodic job: refresh aggregates and popularity rows of every business (no request needed)."""
    for negocio_id in session.exec(select(db.NegocioT.id)).all():
        popularidad(session, negocio_id, now)


def popularidad(session: Session, negocio_id: int, now: datetime) -> list[dict]:
    """Recompute aggregates and the `popularidad` rows, and return them ranked, best first."""
    recomputar_agregados(session, negocio_id, now)
    local = now.astimezone(TZ)
    hoy, hora = local.date(), local.hour
    productos = session.exec(
        select(db.ProductoT).where(
            db.ProductoT.negocio_id == negocio_id, col(db.ProductoT.activo).is_(True), col(db.ProductoT.disponible).is_(True)
        )
    ).all()
    unidades = {p.id: {"hoy": 0, "ayer": 0, "mismo": 0, "semana": 0.0} for p in productos}
    for v in session.exec(select(VentaAgregadaT).where(VentaAgregadaT.negocio_id == negocio_id)):
        if v.producto_id not in unidades:
            continue
        u = unidades[v.producto_id]
        edad = (hoy - v.fecha).days
        en_banda = v.hora <= hora  # same hour band: yesterday is only compared up to the current hour
        if edad == 0 and en_banda:
            u["hoy"] += v.unidades
        elif edad == 1 and en_banda:
            u["ayer"] += v.unidades
        elif edad == 7 and en_banda:
            u["mismo"] += v.unidades
        if 0 <= edad < 7:
            u["semana"] += v.unidades * 0.5 ** (edad / VIDA_MEDIA_DIAS)
    total_hoy = sum(u["hoy"] for u in unidades.values())
    prior = 1 / len(productos) if productos else 0.0
    filas = []
    for p in productos:
        u = unidades[p.id]
        filas.append(
            {
                "producto_id": p.id,
                "nombre": p.nombre,
                "hoy": u["hoy"],
                "ayer": u["ayer"],
                "mismo_dia_semana_pasada": u["mismo"],
                "semana": round(u["semana"], 4),
                "tendencia": (u["hoy"] - u["ayer"]) / max(u["ayer"], 1),
                "participacion": (u["hoy"] + M * prior) / (total_hoy + M),
                "etiquetas": [],
                "_destacado": p.destacado_casa,
            }
        )
    orden_seccion = {
        sec.id: sec.orden for sec in session.exec(select(db.SeccionMenuT).where(db.SeccionMenuT.negocio_id == negocio_id))
    }
    orden_menu = {p.id: (orden_seccion.get(p.seccion_id, 10**9), p.id) for p in productos}
    max_hoy = max((f["hoy"] for f in filas), default=0)
    max_semana = max((f["semana"] for f in filas), default=0.0)
    by_id = {p.id: p for p in productos}
    for f in filas:
        etiquetas = f["etiquetas"]
        if f["hoy"] >= MIN_VENTAS_TOP and f["hoy"] == max_hoy:
            etiquetas.append(FUEGO)
        if f["hoy"] >= MIN_VENTAS_ALZA and f["tendencia"] >= UMBRAL_ALZA:
            etiquetas.append(ALZA)
        if f["semana"] >= MIN_SEMANA and f["semana"] == max_semana:
            etiquetas.append(SEMANA)
        if f["_destacado"]:
            etiquetas.append(CASA)
        nuevo_hasta = by_id[f["producto_id"]].nuevo_hasta
        if nuevo_hasta is not None and _utc(nuevo_hasta) > now:
            etiquetas.append(NUEVO)
    filas.sort(key=lambda f: (-f["participacion"], not f["_destacado"], orden_menu[f["producto_id"]]))
    vigentes = {f["producto_id"] for f in filas}
    for viejo in session.exec(select(PopularidadT).where(PopularidadT.negocio_id == negocio_id)).all():
        if viejo.producto_id not in vigentes:
            session.delete(viejo)
    for f in filas:
        row = session.get(PopularidadT, (negocio_id, f["producto_id"])) or PopularidadT(
            negocio_id=negocio_id, producto_id=f["producto_id"]
        )
        row.hoy, row.ayer, row.mismo_dia_semana_pasada = f["hoy"], f["ayer"], f["mismo_dia_semana_pasada"]
        row.semana, row.tendencia, row.participacion = f["semana"], f["tendencia"], f["participacion"]
        row.etiquetas, row.calculado_en = f["etiquetas"], now
        session.add(row)
        del f["_destacado"]
    session.commit()
    return filas
