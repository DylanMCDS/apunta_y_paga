from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlmodel import Session

from app.db import NegocioT
from app.routers.webhooks import get_session
from app.services import letreros

router = APIRouter(tags=["negocio"])


def get_sign_business_id() -> int:
    # APY-047 will supply the authenticated business for staff-only operations.
    raise HTTPException(status_code=503, detail="Autenticación del personal no disponible")


@router.post("/negocio/letreros/{qr_token}/revocar")
def revoke_sign(
    qr_token: str,
    session: Annotated[Session, Depends(get_session)],
    business_id: Annotated[int, Depends(get_sign_business_id)],
) -> dict[str, str]:
    new_token = letreros.rotate_token(session, qr_token, business_id)
    if new_token is None:
        raise HTTPException(status_code=404, detail="Letrero no válido")
    return {"qr_token": new_token}


def get_wa_me_link() -> letreros.WhatsAppLink | None:
    # Printing with a web QR also works on builds that do not yet include APY-023.
    try:
        from app.services.whatsapp import get_whatsapp
    except ModuleNotFoundError as error:
        if error.name != "app.services.whatsapp":
            raise
        return None
    return get_whatsapp().wa_me_link


@router.get("/negocio/letreros.pdf", response_class=Response)
def download_signs(
    request: Request,
    session: Annotated[Session, Depends(get_session)],
    wa_me_link: Annotated[letreros.WhatsAppLink | None, Depends(get_wa_me_link)],
) -> Response:
    signs = letreros.active_signs(session)
    if not signs:
        raise HTTPException(status_code=404, detail="No hay letreros activos")
    business = session.get(NegocioT, signs[0][0].negocio_id)

    return Response(
        letreros.render_pdf(signs, str(request.base_url), wa_me_link, business=business),
        media_type="application/pdf",
        headers={
            "Content-Disposition": 'attachment; filename="letreros.pdf"',
            "Cache-Control": "no-store",
        },
    )
