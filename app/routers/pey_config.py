"""PUT /negocio/pey: the owner connects the business's pey account (APY-058).

Values are never returned: only the last 4 chars and the webhook URL to register in pey.
Role: with STAFF_AUTH on, the staff middleware sets `request.state.staff`; only `dueño` passes.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, ValidationError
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


def current_staff(request: Request):
    """The authenticated staff set by the staff middleware (APY-047); None when absent."""
    return getattr(request.state, "staff", None)


def _actor(staff, negocio_id: int) -> str:
    """Fail closed in every configuration: only the dueño of THIS business passes."""
    if staff is None or getattr(staff, "rol", None) != "dueño":
        raise HTTPException(status_code=403, detail="solo el dueño")
    if getattr(staff, "negocio_id", None) != negocio_id:
        raise HTTPException(status_code=403, detail="negocio ajeno")
    return str(getattr(staff, "personal_id", None) or "dueño")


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
async def put_pey(
    request: Request,
    session: Annotated[Session, Depends(get_session)],
    staff: Annotated[object, Depends(current_staff)],
) -> dict:
    # Parsed by hand so a 422 never echoes the credential inputs back.
    try:
        body = PeyConfigIn.model_validate_json(await request.body())
    except ValidationError:
        raise HTTPException(status_code=422, detail="datos inválidos")
    actor = _actor(staff, body.negocio_id)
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
    session: Annotated[Session, Depends(get_session)],
    staff: Annotated[object, Depends(current_staff)],
    negocio_id: int = 1,
) -> dict:
    _actor(staff, negocio_id)
    negocio = session.get(db.NegocioT, negocio_id)
    if negocio is None:
        raise HTTPException(status_code=404, detail="negocio no encontrado")
    return _view(negocio)
