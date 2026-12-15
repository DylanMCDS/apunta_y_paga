"""APY-090: /sesiones/{id}/presupuesto. Private to the participant (identified by the table cookie)."""

from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from app import db
from app.services import mesa
from app.services import presupuesto as service
from app.services.optimizador import MAX_PERSONAS
from app.services.presupuesto import MAX_PROPINA_PCT, PresupuestoRefused

router = APIRouter(tags=["presupuesto"])


def get_session():
    with Session(db.get_engine()) as session:
        yield session


Db = Annotated[Session, Depends(get_session)]
Cookie_ = Annotated[str | None, Cookie(alias=mesa.COOKIE)]


class PresupuestoIn(BaseModel):
    monto_cents: Annotated[int, Field(gt=0, le=100_000_000, strict=True)]
    incluye_propina: bool = True
    propina_pct: Annotated[int, Field(ge=0, le=MAX_PROPINA_PCT, strict=True)] = 0
    personas: Annotated[int, Field(ge=1, le=MAX_PERSONAS, strict=True)] = 1


class ItemIn(BaseModel):
    producto_id: Annotated[int, Field(gt=0, strict=True)]
    cantidad: Annotated[int, Field(gt=0, le=99, strict=True)]
    variante_id: int | None = None
    modificadores: list[int] = []


class RevisarIn(BaseModel):
    items: Annotated[list[ItemIn], Field(min_length=1)]


def _participante(session: Session, sesion_id: int, cookie: str | None) -> db.ParticipanteT:
    """Only a participant at this table touches their own budget."""
    cliente_id = mesa.read_cookie(cookie)
    if cliente_id is None:
        raise HTTPException(status_code=401, detail="Escanea la mesa para continuar")
    participante = session.exec(
        select(db.ParticipanteT).where(
            db.ParticipanteT.sesion_id == sesion_id,
            db.ParticipanteT.cliente_id == cliente_id,
            db.ParticipanteT.estado == "activo",
        )
    ).first()
    if participante is None:
        raise HTTPException(status_code=403, detail="No estás en esta mesa")
    return participante


def _guard(call):
    try:
        return call()
    except PresupuestoRefused as error:
        raise HTTPException(status_code=error.status, detail=error.detail) from error


@router.put("/sesiones/{sesion_id}/presupuesto")
def fijar(sesion_id: int, body: PresupuestoIn, session: Db, apy_cliente: Cookie_ = None) -> dict:
    participante = _participante(session, sesion_id, apy_cliente)
    _guard(
        lambda: service.fijar(
            session,
            sesion_id,
            participante.id,
            monto=body.monto_cents,
            incluye_propina=body.incluye_propina,
            propina_pct=body.propina_pct,
            personas=body.personas,
        )
    )
    return service.estado(session, sesion_id, participante.id)


@router.get("/sesiones/{sesion_id}/presupuesto")
def ver(sesion_id: int, session: Db, apy_cliente: Cookie_ = None) -> dict:
    participante = _participante(session, sesion_id, apy_cliente)
    e = service.estado(session, sesion_id, participante.id)
    if e is None:
        raise HTTPException(status_code=404, detail="Aún no declaras un presupuesto")
    return e


@router.delete("/sesiones/{sesion_id}/presupuesto", status_code=204)
def quitar(sesion_id: int, session: Db, apy_cliente: Cookie_ = None) -> Response:
    participante = _participante(session, sesion_id, apy_cliente)
    service.borrar(session, sesion_id, participante.id)
    return Response(status_code=204)


@router.post("/sesiones/{sesion_id}/presupuesto/revisar")
def revisar(sesion_id: int, body: RevisarIn, session: Db, apy_cliente: Cookie_ = None) -> dict:
    """Ask before sending an order: does it go over the budget, and what would fit instead."""
    participante = _participante(session, sesion_id, apy_cliente)
    return _guard(
        lambda: service.revisar(session, sesion_id, participante.id, [i.model_dump() for i in body.items])
    )
