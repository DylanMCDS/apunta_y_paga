"""Owner live map: every lugar of the negocio with its open session (APY-011)."""

from sqlmodel import Session, select

from app import db

# Map state (web VenueMap EstadoMesa) from the APY-002 sesion state; no open session = libre.
ESTADO_MESA = {
    "ABIERTA": "comiendo",
    "CUENTA_PEDIDA": "cuenta",
    "COBRANDO": "cobrando",
    "PARCIAL": "cobrando",
    "PAGADA": "pagado",
}


def primer_negocio_id(session: Session) -> int | None:
    return session.exec(select(db.NegocioT.id).order_by(db.NegocioT.id)).first()


def _mesa(session: Session, lugar: db.LugarT, marker_id: int | None) -> dict:
    sesion = session.exec(
        select(db.SesionT)
        .where(db.SesionT.lugar_id == lugar.id, db.SesionT.estado != "CERRADA")
        .order_by(db.SesionT.id.desc())
    ).first()
    mesa = {
        "lugar_id": lugar.id,
        "nombre": lugar.nombre,
        "plano_x": lugar.plano_x,
        "plano_y": lugar.plano_y,
        "marker_id": marker_id,
        "estado": "libre",
        "sesion_id": None,
        "sesion_estado": None,
        "total_cents": 0,
        "pagado_cents": 0,
        "participantes": [],
    }
    if sesion is None:
        return mesa

    cobros = session.exec(select(db.CobroT).where(db.CobroT.sesion_id == sesion.id)).all()
    cargos = session.exec(select(db.CargoT).where(db.CargoT.sesion_id == sesion.id)).all()
    participantes = session.exec(
        select(db.ParticipanteT, db.ClienteT)
        .join(db.ClienteT, db.ClienteT.id == db.ParticipanteT.cliente_id)
        .where(db.ParticipanteT.sesion_id == sesion.id)
        .order_by(db.ParticipanteT.id)
    ).all()
    mesa.update(
        estado=ESTADO_MESA.get(sesion.estado, "libre"),
        sesion_id=sesion.id,
        sesion_estado=sesion.estado,
        total_cents=sum(c.cantidad * c.precio_unitario_congelado for c in cargos),
        pagado_cents=sum(c.monto for c in cobros if c.estado == "PAGADO"),
    )
    for participante, cliente in participantes:
        suyos = [c for c in cobros if c.participante_id == participante.id]
        mesa["participantes"].append(
            {
                "participante_id": participante.id,
                "nombre": cliente.nombre_opcional or "Invitado",
                "monto_cents": sum(c.monto for c in suyos),
                "cobro_estado": suyos[-1].estado if suyos else None,
                "pagado": bool(suyos) and all(c.estado == "PAGADO" for c in suyos),
            }
        )
    return mesa


def build_mapa(session: Session, negocio_id: int) -> dict:
    lugares = session.exec(
        select(db.LugarT).where(db.LugarT.negocio_id == negocio_id).order_by(db.LugarT.id)
    ).all()
    markers: dict[int, int] = {}
    for letrero in session.exec(
        select(db.LetreroT).where(db.LetreroT.revocado_en.is_(None))  # type: ignore[union-attr]
    ):
        markers.setdefault(letrero.lugar_id, letrero.marker_id)
    return {
        "negocio_id": negocio_id,
        "mesas": [_mesa(session, lugar, markers.get(lugar.id)) for lugar in lugares],
    }
