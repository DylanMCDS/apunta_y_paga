from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlmodel import Session

from app.db import NegocioT
from app.routers.staff_auth import require_staff
from app.routers.webhooks import get_session
from app.services import letreros
from app.services.staff_auth import MANAGERS, Principal

router = APIRouter(tags=["negocio"])


def get_sign_business_id(
    staff: Annotated[Principal, Depends(require_staff(*MANAGERS))],
) -> int:
    return staff.negocio_id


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
    business_id: Annotated[int, Depends(get_sign_business_id)],
    wa_me_link: Annotated[letreros.WhatsAppLink | None, Depends(get_wa_me_link)],
) -> Response:
    business = session.get(NegocioT, business_id)
    signs = letreros.active_signs(session, business_id)
    if business is None or not signs:
        raise HTTPException(status_code=404, detail="No hay letreros activos")

    return Response(
        letreros.render_pdf(signs, str(request.base_url), wa_me_link, business=business),
        media_type="application/pdf",
        headers={
            "Content-Disposition": 'attachment; filename="letreros.pdf"',
            "Cache-Control": "no-store",
        },
    )
