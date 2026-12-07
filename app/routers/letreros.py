from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlmodel import Session

from app.routers.webhooks import get_session
from app.services import letreros

router = APIRouter(tags=["negocio"])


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

    return Response(
        letreros.render_pdf(signs, str(request.base_url), wa_me_link),
        media_type="application/pdf",
        headers={
            "Content-Disposition": 'attachment; filename="letreros.pdf"',
            "Cache-Control": "no-store",
        },
    )
