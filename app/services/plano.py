"""Floor plan backend: places CRUD with letreros, plan layout and staff per place (APY-060).

The plan layout and the staff per place live in `negocio.config_json` ("plano",
"asignaciones"): no schema change, and `GET /negocio/mapa` keeps its shape.
"""

from datetime import UTC, datetime
from secrets import token_urlsafe

from sqlmodel import Session, col, select, update

from app import db
from app.services import auditoria

MAX_MARKER = 1000  # letreros print ArUco DICT_4X4_1000


class PlanoRefused(ValueError):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status


def _lugar(session: Session, negocio_id: int, lugar_id: int) -> db.LugarT:
    lugar = session.get(db.LugarT, lugar_id)
    if lugar is None or lugar.negocio_id != negocio_id or not lugar.activo:
        raise PlanoRefused(404, "lugar no encontrado")
    return lugar


def _siguiente_marker(session: Session, negocio_id: int) -> int:
    usados = set(
        session.exec(
            select(db.LetreroT.marker_id)
            .join(db.LugarT, col(db.LugarT.id) == col(db.LetreroT.lugar_id))
            .where(
                db.LugarT.negocio_id == negocio_id,
                col(db.LetreroT.revocado_en).is_(None),
            )
        )
    )
    for marker in range(MAX_MARKER):
        if marker not in usados:
            return marker
    raise PlanoRefused(409, "no quedan marcadores libres")


def _aplicar(lugar: db.LugarT, datos: dict) -> None:
    campos = {
        "nombre": "nombre",
        "tipo": "tipo",
        "x": "plano_x",
        "y": "plano_y",
        "radio": "radio",
    }
    for clave, atributo in campos.items():
        if clave in datos:
            setattr(lugar, atributo, datos[clave])


def crear_lugar(
    session: Session, negocio_id: int, datos: dict, *, actor: str
) -> db.LugarT:
    lugar = db.LugarT(negocio_id=negocio_id, nombre="", plano_x=0, plano_y=0)
    _aplicar(lugar, datos)
    session.add(lugar)
    session.flush()
    letrero = db.LetreroT(
        qr_token=token_urlsafe(24),
        lugar_id=lugar.id,
        marker_id=_siguiente_marker(session, negocio_id),
    )
    session.add(letrero)
    auditoria.registrar(
        session,
        negocio_id,
        actor,
        "lugar_creado",
        {"lugar_id": lugar.id, "marker_id": letrero.marker_id},
    )
    session.commit()
    session.refresh(lugar)
    return lugar


def editar_lugar(
    session: Session, negocio_id: int, lugar_id: int, datos: dict, *, actor: str
) -> db.LugarT:
    lugar = _lugar(session, negocio_id, lugar_id)
    _aplicar(lugar, datos)
    auditoria.registrar(
        session, negocio_id, actor, "lugar_editado", {"lugar_id": lugar.id, **datos}
    )
    session.commit()
    session.refresh(lugar)
    return lugar


def desactivar_lugar(
    session: Session, negocio_id: int, lugar_id: int, *, actor: str
) -> None:
    """Soft delete: the place stays for history; its letreros are revoked so old signs stop working."""
    lugar = _lugar(session, negocio_id, lugar_id)
    abierta = session.exec(
        select(db.SesionT.id).where(
            db.SesionT.lugar_id == lugar.id, db.SesionT.estado != "CERRADA"
        )
    ).first()
    if abierta is not None:
        raise PlanoRefused(409, "el lugar tiene una sesión abierta")
    lugar.activo = False
    session.exec(
        update(db.LetreroT)
        .where(
            col(db.LetreroT.lugar_id) == lugar.id,
            col(db.LetreroT.revocado_en).is_(None),
        )
        .values(revocado_en=datetime.now(UTC))
    )
    auditoria.registrar(
        session, negocio_id, actor, "lugar_desactivado", {"lugar_id": lugar.id}
    )
    session.commit()


def _negocio(session: Session, negocio_id: int) -> db.NegocioT:
    negocio = session.get(db.NegocioT, negocio_id)
    if negocio is None:
        raise PlanoRefused(404, "negocio no encontrado")
    return negocio


def guardar_plano(
    session: Session, negocio_id: int, plano: dict, *, actor: str
) -> dict:
    negocio = _negocio(session, negocio_id)
    # JSON columns are not change-tracked in place: assign a new dict.
    negocio.config_json = {**(negocio.config_json or {}), "plano": plano}
    auditoria.registrar(session, negocio_id, actor, "plano_guardado", plano)
    session.commit()
    return plano


def asignar_personal(
    session: Session,
    negocio_id: int,
    lugar_id: int,
    personal_ids: list[int],
    *,
    actor: str,
) -> list[int]:
    _lugar(session, negocio_id, lugar_id)
    ids = sorted(set(personal_ids))
    if ids:
        propios = set(
            session.exec(
                select(db.PersonalT.id).where(
                    col(db.PersonalT.id).in_(ids),
                    db.PersonalT.negocio_id == negocio_id,
                    db.PersonalT.activo.is_(True),
                )
            )
        )
        if propios != set(ids):
            raise PlanoRefused(422, "personal no encontrado en este negocio")
    negocio = _negocio(session, negocio_id)
    config = negocio.config_json or {}
    asignaciones = {**config.get("asignaciones", {}), str(lugar_id): ids}
    negocio.config_json = {**config, "asignaciones": asignaciones}
    auditoria.registrar(
        session,
        negocio_id,
        actor,
        "personal_asignado",
        {"lugar_id": lugar_id, "personal_ids": ids},
    )
    session.commit()
    return ids
