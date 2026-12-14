"""Floor plan endpoints for dueño/encargado (APY-060): places CRUD, plan layout, staff per place."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlmodel import Session, col, select

from app import db
from app.routers.staff_auth import require_staff
from app.services import plano
from app.services.staff_auth import Principal

router = APIRouter(tags=["plano"])


def get_session():
    with Session(db.get_engine()) as session:
        yield session


Db = Annotated[Session, Depends(get_session)]
Manager = Annotated[Principal, Depends(require_staff("dueño", "encargado"))]

Tipo = Literal["mesa", "barra", "zona", "caja", "otro"]
Coord = Annotated[int, Field(ge=0, le=10_000)]


class LugarIn(BaseModel):
    nombre: str = Field(min_length=1, max_length=80)
    tipo: Tipo = "mesa"
    x: Coord
    y: Coord
    radio: Annotated[int, Field(gt=0, le=1000)] | None = None


class LugarPatch(BaseModel):
    nombre: str | None = Field(default=None, min_length=1, max_length=80)
    tipo: Tipo | None = None
    x: Coord | None = None
    y: Coord | None = None
    radio: Annotated[int, Field(gt=0, le=1000)] | None = None


class Punto(BaseModel):
    x: Coord
    y: Coord


class PlanoIn(BaseModel):
    caja: Punto
    rotacion: Annotated[int, Field(ge=0, lt=360)] = 0
    ancho: Annotated[int, Field(gt=0, le=10_000)]
    alto: Annotated[int, Field(gt=0, le=10_000)]


class PersonalIn(BaseModel):
    personal_ids: Annotated[list[int], Field(max_length=100)]


def _out(session: Session, lugar: db.LugarT) -> dict:
    marker = session.exec(
        select(db.LetreroT.marker_id).where(
            db.LetreroT.lugar_id == lugar.id, col(db.LetreroT.revocado_en).is_(None)
        )
    ).first()
    return {
        "id": lugar.id,
        "nombre": lugar.nombre,
        "tipo": lugar.tipo,
        "x": lugar.plano_x,
        "y": lugar.plano_y,
        "radio": lugar.radio,
        "activo": lugar.activo,
        "marker_id": marker,
    }


def _refused(exc: plano.PlanoRefused) -> HTTPException:
    return HTTPException(status_code=exc.status, detail=str(exc))


def _actor(staff: Principal) -> str:
    return f"personal:{staff.personal_id}"


@router.post("/api/negocio/lugares", status_code=201, include_in_schema=False)
@router.post("/negocio/lugares", status_code=201)
def crear(body: LugarIn, session: Db, staff: Manager) -> dict:
    try:
        lugar = plano.crear_lugar(
            session, staff.negocio_id, body.model_dump(), actor=_actor(staff)
        )
    except plano.PlanoRefused as exc:
        raise _refused(exc)
    return _out(session, lugar)


@router.patch("/api/negocio/lugares/{lugar_id}", include_in_schema=False)
@router.patch("/negocio/lugares/{lugar_id}")
def editar(lugar_id: int, body: LugarPatch, session: Db, staff: Manager) -> dict:
    try:
        lugar = plano.editar_lugar(
            session,
            staff.negocio_id,
            lugar_id,
            body.model_dump(exclude_unset=True),
            actor=_actor(staff),
        )
    except plano.PlanoRefused as exc:
        raise _refused(exc)
    return _out(session, lugar)


@router.delete("/api/negocio/lugares/{lugar_id}", include_in_schema=False)
@router.delete("/negocio/lugares/{lugar_id}")
def desactivar(lugar_id: int, session: Db, staff: Manager) -> dict:
    try:
        plano.desactivar_lugar(session, staff.negocio_id, lugar_id, actor=_actor(staff))
    except plano.PlanoRefused as exc:
        raise _refused(exc)
    return {"id": lugar_id, "activo": False}


@router.put("/api/negocio/plano", include_in_schema=False)
@router.put("/negocio/plano")
def guardar(body: PlanoIn, session: Db, staff: Manager) -> dict:
    try:
        return plano.guardar_plano(
            session, staff.negocio_id, body.model_dump(), actor=_actor(staff)
        )
    except plano.PlanoRefused as exc:
        raise _refused(exc)


@router.put("/api/negocio/lugares/{lugar_id}/personal", include_in_schema=False)
@router.put("/negocio/lugares/{lugar_id}/personal")
def asignar(lugar_id: int, body: PersonalIn, session: Db, staff: Manager) -> dict:
    try:
        ids = plano.asignar_personal(
            session, staff.negocio_id, lugar_id, body.personal_ids, actor=_actor(staff)
        )
    except plano.PlanoRefused as exc:
        raise _refused(exc)
    return {"lugar_id": lugar_id, "personal_ids": ids}
