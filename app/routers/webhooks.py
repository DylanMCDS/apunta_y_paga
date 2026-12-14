import json
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app import db
from app.services import escalera, ledger
from app.services.pey import llaves, webhook

router = APIRouter()


def get_session():
    with Session(db.get_engine()) as session:
        yield session


@router.post("/webhooks/pey/{negocio_id}")
async def pey_webhook(
    negocio_id: int, request: Request, session: Annotated[Session, Depends(get_session)]
) -> dict:
    body = (
        await request.body()
    )  # raw bytes: the signature covers them, not the parsed JSON
    h = request.headers
    msg_id = h.get("webhook-id", "")
    try:
        secret = llaves.webhook_secret(session, negocio_id)
    except llaves.LlavesError:
        raise HTTPException(status_code=503, detail="llaves no legibles")
    if not webhook.verify(
        secret,
        msg_id,
        h.get("webhook-timestamp", ""),
        h.get("webhook-signature", ""),
        body,
    ):
        raise HTTPException(status_code=401, detail="firma inválida")
    try:
        payload = json.loads(body)
    except ValueError:
        raise HTTPException(status_code=400, detail="cuerpo inválido")
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="cuerpo inválido")

    clean = webhook.sanitize(payload)
    session.add(
        db.EventoPeyT(
            pey_event_id=msg_id,
            tipo=str(clean.get("type", "")),
            payload_json=clean,
            firma_valida=True,
        )
    )
    events = None
    payment = webhook.paid_payment(payload)
    try:
        session.flush()  # the UNIQUE pey_event_id decides duplicates before any state changes
        if payment is not None:
            events = escalera.apply_payment(session, negocio_id, payment)
        session.commit()
    except IntegrityError:
        session.rollback()
        return {"status": "duplicado"}
    if events:
        ledger.publish_all(events)
    return {"status": "ok" if events else "ignorado"}
