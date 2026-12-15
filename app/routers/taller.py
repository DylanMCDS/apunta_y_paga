from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response
from pydantic import BaseModel
from sqlmodel import Session, select

from app import db
from app.routers.cobros import get_pey
from app.routers.staff_auth import require_staff
from app.routers.webhooks import get_session
from app.services import mesa, staff_auth, taller
from app.services.staff_auth import Principal

router = APIRouter(tags=["taller"])


class Item(BaseModel):
    concepto: str
    monto: int
    urgente: bool = False


class Cotizacion(BaseModel):
    items: list[Item]
    anticipo_pct: int


class Foto(BaseModel):
    contenido_b64: str
    tipo: str
    nota: str | None = None


def _raise(e: taller.TallerError):
    raise HTTPException(status_code=e.status, detail=e.detail)


def _staff(request: Request) -> Principal | None:
    return getattr(request.state, "staff", None) or staff_auth.read_session(
        request.cookies.get(staff_auth.COOKIE)
    )


def _participante(session: Session, sesion_id: int, apy_cliente: str | None) -> db.ParticipanteT:
    cliente_id = mesa.read_cookie(apy_cliente)
    if cliente_id is None:
        raise HTTPException(401, "Verifica tu teléfono primero")
    p = session.exec(
        select(db.ParticipanteT).where(
            db.ParticipanteT.sesion_id == sesion_id,
            db.ParticipanteT.cliente_id == cliente_id,
            db.ParticipanteT.estado == "activo",
        )
    ).first()
    if p is None:
        raise HTTPException(403, "No participas en esta sesión")
    return p


@router.post("/api/taller/{sesion_id}/cotizacion", status_code=201)
def crear_cotizacion(
    sesion_id: int,
    body: Cotizacion,
    session: Annotated[Session, Depends(get_session)],
    staff: Annotated[Principal, Depends(require_staff("dueño", "encargado", "operador"))],
) -> dict:
    try:
        taller.crear_cotizacion(
            session, staff.negocio_id, sesion_id, [i.model_dump() for i in body.items], body.anticipo_pct
        )
        return taller.ver(session, sesion_id)
    except taller.TallerError as e:
        _raise(e)


@router.get("/api/taller/{sesion_id}/cotizacion")
def ver_cotizacion(
    sesion_id: int,
    request: Request,
    session: Annotated[Session, Depends(get_session)],
    apy_cliente: Annotated[str | None, Cookie()] = None,
) -> dict:
    """The customer of the session (cookie) or its business staff."""
    staff = _staff(request)
    try:
        if staff is not None:
            taller._sesion_of(session, staff.negocio_id, sesion_id)
        else:
            _participante(session, sesion_id, apy_cliente)
        return taller.ver(session, sesion_id)
    except taller.TallerError as e:
        _raise(e)


@router.post("/api/taller/{sesion_id}/aprobar")
def aprobar(
    sesion_id: int,
    session: Annotated[Session, Depends(get_session)],
    pey: Annotated[object, Depends(get_pey)],
    apy_cliente: Annotated[str | None, Cookie()] = None,
) -> dict:
    participante = _participante(session, sesion_id, apy_cliente)
    try:
        return taller.aprobar(session, sesion_id, participante, pey)
    except taller.TallerError as e:
        _raise(e)


@router.post("/api/taller/{sesion_id}/final")
def cobrar_final(
    sesion_id: int,
    session: Annotated[Session, Depends(get_session)],
    pey: Annotated[object, Depends(get_pey)],
    staff: Annotated[Principal, Depends(require_staff("dueño", "encargado", "operador"))],
) -> dict:
    try:
        return taller.cobrar_final(session, staff.negocio_id, sesion_id, pey)
    except taller.TallerError as e:
        _raise(e)


@router.post("/api/taller/{sesion_id}/evidencia", status_code=201)
def adjuntar(
    sesion_id: int,
    body: Foto,
    session: Annotated[Session, Depends(get_session)],
    staff: Annotated[Principal, Depends(require_staff("dueño", "encargado", "operador"))],
) -> dict:
    try:
        foto = taller.adjuntar_evidencia(
            session, staff.negocio_id, sesion_id, body.contenido_b64, body.tipo, body.nota
        )
    except taller.TallerError as e:
        _raise(e)
    return {"id": foto.id, "tipo": foto.tipo, "nota": foto.nota}


@router.get("/api/taller/{sesion_id}/evidencia")
def listar(
    sesion_id: int,
    session: Annotated[Session, Depends(get_session)],
    staff: Annotated[Principal, Depends(require_staff("dueño", "encargado", "operador"))],
) -> dict:
    try:
        return {"fotos": taller.listar_evidencia(session, staff.negocio_id, sesion_id)}
    except taller.TallerError as e:
        _raise(e)


@router.get("/api/taller/evidencia/{foto_id}")
def foto(
    foto_id: int,
    session: Annotated[Session, Depends(get_session)],
    staff: Annotated[Principal, Depends(require_staff("dueño", "encargado", "operador"))],
) -> Response:
    try:
        f = taller.evidencia(session, staff.negocio_id, foto_id)
    except taller.TallerError as e:
        _raise(e)
    return Response(
        f.contenido, media_type=f.tipo, headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"}
    )
