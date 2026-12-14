"""WebSocket relays of the in-process realtime hub (APY-002). Topics: negocio:{id}, sesion:{id}."""

import asyncio
from typing import Annotated

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from sqlmodel import Session

from app.routers.webhooks import get_session
from app.services import mapa, realtime

router = APIRouter(tags=["ws"])

POLL_SECONDS = 0.25


async def _relay(websocket: WebSocket, topic: str) -> None:
    await websocket.accept()
    sub = realtime.subscribe(topic)
    # The client never sends data; receive() is how a normal close (1000) is noticed with no events flowing.
    closed = asyncio.create_task(_until_disconnect(websocket))
    try:
        while not closed.done():
            try:
                event = await asyncio.wait_for(sub.get(), POLL_SECONDS)
            except TimeoutError:
                # An event published from another thread does not wake the waiter: drain what is queued.
                if sub.queue.empty():
                    continue
                event = sub.queue.get_nowait()
            await websocket.send_json(event)
    except WebSocketDisconnect:
        pass
    finally:
        closed.cancel()
        sub.close()


async def _until_disconnect(websocket: WebSocket) -> None:
    try:
        while True:
            message = await websocket.receive()
            if message["type"] == "websocket.disconnect":
                return
    except (WebSocketDisconnect, RuntimeError):
        return


@router.websocket("/ws/negocio")
@router.websocket("/api/ws/negocio")
async def ws_negocio(websocket: WebSocket, session: Annotated[Session, Depends(get_session)]) -> None:
    negocio_id = mapa.primer_negocio_id(session)
    session.close()
    if negocio_id is None:
        await websocket.close(code=1008)
        return
    await _relay(websocket, f"negocio:{negocio_id}")


@router.websocket("/ws/sesion/{sesion_id}")
@router.websocket("/api/ws/sesion/{sesion_id}")
async def ws_sesion(websocket: WebSocket, sesion_id: int) -> None:
    from app.services import (
        alertas,  # local: the import block is outside this task's region
    )

    alertas.presence_open(sesion_id, alertas.now_utc())  # APY-052: open customer pages
    try:
        await _relay(websocket, f"sesion:{sesion_id}")
    finally:
        alertas.presence_close(sesion_id, alertas.now_utc())
