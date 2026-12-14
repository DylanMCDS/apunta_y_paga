from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response
from sqlmodel import Session

from app.routers.webhooks import get_session
from app.services import mesa, privacidad

router = APIRouter(tags=["privacidad"])


@router.delete("/api/clientes/yo")
def borrar_mis_datos(
    response: Response,
    session: Annotated[Session, Depends(get_session)],
    apy_cliente: Annotated[str | None, Cookie()] = None,
) -> dict:
    """ARCO: the customer behind the cookie erases their number, nickname and history."""
    cliente_id = mesa.read_cookie(apy_cliente)
    if cliente_id is None:
        raise HTTPException(status_code=401, detail="No hay sesión de cliente")
    resultado = privacidad.borrar_cliente(session, cliente_id)
    response.delete_cookie(mesa.COOKIE)
    conservado = resultado["conservado"]
    return {
        "borrado": True,
        "conservado": conservado,
        "mensaje": "Borramos tu número, tu apodo y tu historial."
        + (" Solo conservamos los tickets de pago que el negocio debe guardar." if conservado else ""),
    }
