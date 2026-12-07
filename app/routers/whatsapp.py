import json
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse
from sqlmodel import Session

from app.routers.webhooks import get_session
from app.services.whatsapp import get_whatsapp

router = APIRouter()
log = logging.getLogger(__name__)


@router.get("/webhooks/whatsapp", response_class=PlainTextResponse)
def verify(
    mode: Annotated[str, Query(alias="hub.mode")] = "",
    token: Annotated[str, Query(alias="hub.verify_token")] = "",
    challenge: Annotated[str, Query(alias="hub.challenge")] = "",
) -> str:
    out = get_whatsapp().verify_webhook(mode, token, challenge)
    if out is None:
        raise HTTPException(status_code=403, detail="token inválido")
    return out


@router.post("/webhooks/whatsapp")
async def inbound(
    request: Request, session: Annotated[Session, Depends(get_session)]
) -> dict:
    wa = get_whatsapp()
    body = await request.body()  # the signature covers the raw bytes
    if not wa.verify_signature(body, request.headers.get("x-hub-signature-256", "")):
        raise HTTPException(status_code=401, detail="firma inválida")
    try:
        payload = json.loads(body)
    except ValueError:
        raise HTTPException(status_code=400, detail="cuerpo inválido")
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="cuerpo inválido")
    for to, text in wa.handle_inbound(session, payload):
        try:
            wa.send_message(to, text)
        except Exception:  # noqa: BLE001 - Meta retries on non-2xx; the link is already stored
            log.warning("whatsapp send failed")
    return {"status": "ok"}
