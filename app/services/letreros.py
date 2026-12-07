"""Print-ready table signs for Apunta y Cobra."""

from collections.abc import Callable
from io import BytesIO
from urllib.parse import quote

import cv2
import qrcode
from PIL import Image
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import cm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas
from sqlmodel import Session, col, select

from app.db import LetreroT, LugarT, NegocioT

# APY-005 specifies a 15 cm black square plus a 2.5 cm quiet zone on each side.
MARKER_PRINT_SIZE = 20 * cm
WhatsAppLink = Callable[[str], str | None]


def table_url(public_url: str, token: str) -> str:
    return f"{public_url.rstrip('/')}/l/{quote(token, safe='')}"


def qr_image(
    public_url: str, token: str, wa_me_link: WhatsAppLink | None = None
) -> Image.Image:
    whatsapp_url = (
        wa_me_link(f"Hola, quiero entrar a mi mesa. Código: {token}")
        if wa_me_link
        else None
    )
    return qrcode.make(whatsapp_url or table_url(public_url, token)).get_image()


def marker_image(marker_id: int) -> Image.Image:
    dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_1000)
    marker = cv2.aruco.generateImageMarker(dictionary, marker_id, 360, borderBits=1)
    return Image.fromarray(
        cv2.copyMakeBorder(marker, 60, 60, 60, 60, cv2.BORDER_CONSTANT, value=255)
    )


def active_signs(session: Session) -> list[tuple[LugarT, LetreroT]]:
    # The MVP serves one business. Use its first business record consistently.
    business = select(NegocioT.id).order_by(NegocioT.id).limit(1).scalar_subquery()
    query = (
        select(LugarT, LetreroT)
        .join(LetreroT, col(LetreroT.lugar_id) == col(LugarT.id))
        .where(LugarT.negocio_id == business, col(LetreroT.revocado_en).is_(None))
        .order_by(LugarT.id, LetreroT.marker_id, LetreroT.qr_token)
    )
    signs = {}
    for place, sign in session.exec(query):
        signs.setdefault(place.id, (place, sign))
    return list(signs.values())


def render_pdf(
    signs: list[tuple[LugarT, LetreroT]],
    public_url: str,
    wa_me_link: WhatsAppLink | None = None,
) -> bytes:
    buffer = BytesIO()
    pdf = Canvas(buffer, pagesize=letter)
    pdf.setTitle("Letreros de mesa · Apunta y Cobra")
    width, height = letter
    center = width / 2
    for place, sign in signs:
        title_font = "Helvetica-Bold"
        title_width = pdf.stringWidth(place.nombre, title_font, 26)
        font_size = 26 * min(1, (width - 2 * cm) / max(title_width, 1))
        pdf.setFont(title_font, font_size)
        pdf.drawCentredString(center, height - 1.3 * cm, place.nombre)
        pdf.setFont("Helvetica", 11)
        pdf.drawCentredString(center, height - 2 * cm, "Escanea para entrar a tu mesa")

        qr = qr_image(public_url, sign.qr_token, wa_me_link)
        qr_size = 3.8 * cm
        pdf.drawImage(
            ImageReader(qr), center - qr_size / 2, 21.6 * cm, qr_size, qr_size
        )

        url = table_url(public_url, sign.qr_token)
        url_width = pdf.stringWidth(url, "Helvetica", 10)
        url_size = 10 * min(1, (width - 2 * cm) / url_width)
        pdf.setFont("Helvetica", url_size)
        pdf.drawCentredString(center, 21.2 * cm, url)

        pdf.drawImage(
            ImageReader(marker_image(sign.marker_id)),
            center - MARKER_PRINT_SIZE / 2,
            0.9 * cm,
            MARKER_PRINT_SIZE,
            MARKER_PRINT_SIZE,
        )
        pdf.setFont("Helvetica", 9)
        pdf.drawCentredString(center, 0.5 * cm, "Imprime al 100 % (tamaño real)")
        pdf.showPage()
    pdf.save()
    return buffer.getvalue()
