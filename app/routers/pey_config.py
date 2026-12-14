"""PUT /negocio/pey: the owner connects the business's pey account (APY-058).

Values are never returned: only the last 4 chars and the webhook URL to register in pey.
Role: with STAFF_AUTH on, the staff middleware sets `request.state.staff`; only `dueño` passes.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlmodel import Session

from app import db
from app.config import get_settings
from app.services.pey import llaves

router = APIRouter()


def get_session():
    with Session(db.get_engine()) as session:
        yield session


class PeyConfigIn(BaseModel):
    negocio_id: int = 1
    api_key: str = Field(min_length=8, max_length=512)
    webhook_secret: str = Field(min_length=8, max_length=512)


def _actor(request: Request) -> str:
    staff = getattr(request.state, "staff", None)
    if get_settings().staff_auth and getattr(staff, "rol", None) != "dueño":
        raise HTTPException(status_code=403, detail="solo el dueño")
    return str(getattr(staff, "id", None) or "dueño")


def _webhook_url(negocio_id: int) -> str:
    base = get_settings().public_base_url.rstrip("/")
    return f"{base}/webhooks/pey/{negocio_id}"


def _view(negocio: db.NegocioT) -> dict:
    try:
        key = llaves.decrypt(negocio.pey_key_enc) if negocio.pey_key_enc else None
        secret = (
            llaves.decrypt(negocio.webhook_secret_enc)
            if negocio.webhook_secret_enc
            else None
        )
    except llaves.LlavesError:
        raise HTTPException(status_code=503, detail="llaves no legibles")
    return {
        "conectado": key is not None,
        "api_key_ultimos4": llaves.last4(key) if key else None,
        "webhook_secret_ultimos4": llaves.last4(secret) if secret else None,
        "webhook_url": _webhook_url(negocio.id),
    }


@router.put("/negocio/pey")
def put_pey(
    body: PeyConfigIn,
    request: Request,
    session: Annotated[Session, Depends(get_session)],
) -> dict:
    actor = _actor(request)
    try:
        negocio = llaves.guardar(
            session, body.negocio_id, body.api_key, body.webhook_secret, actor
        )
    except llaves.LlavesError as e:
        raise HTTPException(status_code=503, detail=str(e))
    if negocio is None:
        raise HTTPException(status_code=404, detail="negocio no encontrado")
    session.commit()
    session.refresh(negocio)
    return _view(negocio)


@router.get("/negocio/pey")
def get_pey_config(
    request: Request,
    session: Annotated[Session, Depends(get_session)],
    negocio_id: int = 1,
) -> dict:
    _actor(request)
    negocio = session.get(db.NegocioT, negocio_id)
    if negocio is None:
        raise HTTPException(status_code=404, detail="negocio no encontrado")
    return _view(negocio)
