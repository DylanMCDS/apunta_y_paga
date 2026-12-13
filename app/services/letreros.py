"""Print-ready table signs for Apunta y Cobra."""

from collections.abc import Callable
from datetime import UTC, datetime
from io import BytesIO
from secrets import token_urlsafe
from urllib.parse import quote

import cv2
import qrcode
from PIL import Image
from reportlab.lib.pagesizes import A2
from reportlab.lib.units import cm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas
from sqlmodel import Session, col, select, update

from app.db import LetreroT, LugarT, NegocioT

# APY-005 specifies a 15 cm black square plus a 2.5 cm quiet zone on each side.
MARKER_PRINT_SIZE = 20 * cm
SIGN_INSTRUCTIONS = "Escanea para ver tu cuenta en vivo y pagar desde tu banco. Sin apps."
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


def rotate_token(session: Session, token: str, business_id: int) -> str | None:
    places = select(LugarT.id).where(LugarT.negocio_id == business_id)
    revoke = (
        update(LetreroT)
        .where(
            LetreroT.qr_token == token,
            col(LetreroT.revocado_en).is_(None),
            col(LetreroT.lugar_id).in_(places),
        )
        .values(revocado_en=datetime.now(UTC))
        .returning(col(LetreroT.lugar_id), col(LetreroT.marker_id))
    )
    revoked_sign = session.exec(revoke).one_or_none()
    if revoked_sign is None:
        return None

    place_id, marker_id = revoked_sign
    new_token = token_urlsafe(24)
    session.add(LetreroT(qr_token=new_token, lugar_id=place_id, marker_id=marker_id))
    session.commit()
    return new_token


def wifi_qr_image(config: dict) -> Image.Image | None:
    wifi = config.get("wifi")
    if not isinstance(wifi, dict):
        return None
    ssid, password = wifi.get("ssid"), wifi.get("password")
    if not isinstance(ssid, str) or not ssid or not isinstance(password, str) or not password:
        return None

    def escape(value: str) -> str:
        return "".join(f"\\{character}" if character in '\\;,:"' else character for character in value)

    return qrcode.make(f"WIFI:T:WPA;S:{escape(ssid)};P:{escape(password)};;").get_image()


def draw_face(
    pdf: Canvas,
    business_name: str,
    place_name: str,
    url: str,
    marker: ImageReader,
    table_qr: ImageReader,
    wifi_qr: ImageReader | None,
) -> None:
    width, _ = A2
    center = width / 2
    for text, font, size, y in (
        (business_name, "Helvetica", 15, 27.6),
        (place_name, "Helvetica-Bold", 26, 26.4),
        (SIGN_INSTRUCTIONS, "Helvetica", 11, 25.65),
        (url, "Helvetica", 10, 21.0),
        ("Imprime al 100 % (tamaño real)", "Helvetica", 9, 0.7),
    ):
        text_width = pdf.stringWidth(text, font, size)
        pdf.setFont(font, size * min(1, (width - 2 * cm) / max(text_width, 1)))
        pdf.drawCentredString(center, y * cm, text)

    qr_size = 3.6 * cm
    table_center = center if wifi_qr is None else center - 2.5 * cm
    pdf.drawImage(table_qr, table_center - qr_size / 2, 21.7 * cm, qr_size, qr_size)
    if wifi_qr is not None:
        wifi_center = center + 2.5 * cm
        pdf.drawImage(wifi_qr, wifi_center - qr_size / 2, 21.7 * cm, qr_size, qr_size)
        pdf.setFont("Helvetica", 9)
        pdf.drawCentredString(table_center, 21.4 * cm, "Cuenta de la mesa")
        pdf.drawCentredString(wifi_center, 21.4 * cm, "Wi-Fi para clientes")

    pdf.drawImage(
        marker, center - MARKER_PRINT_SIZE / 2, 0.9 * cm, MARKER_PRINT_SIZE, MARKER_PRINT_SIZE
    )


def render_pdf(
    signs: list[tuple[LugarT, LetreroT]],
    public_url: str,
    wa_me_link: WhatsAppLink | None = None,
    *,
    business: NegocioT,
) -> bytes:
    buffer = BytesIO()
    pdf = Canvas(buffer, pagesize=A2)
    pdf.setTitle("Letreros de mesa · Apunta y Cobra")
    width, height = A2
    wifi_image = wifi_qr_image(business.config_json or {})
    wifi_qr = ImageReader(wifi_image) if wifi_image is not None else None
    for place, sign in signs:
        url = table_url(public_url, sign.qr_token)
        marker = ImageReader(marker_image(sign.marker_id))
        table_qr = ImageReader(qr_image(public_url, sign.qr_token, wa_me_link))
        draw_face(pdf, business.nombre, place.nombre, url, marker, table_qr, wifi_qr)
        pdf.saveState()
        pdf.translate(width, height)
        pdf.rotate(180)
        draw_face(pdf, business.nombre, place.nombre, url, marker, table_qr, wifi_qr)
        pdf.restoreState()

        pdf.saveState()
        pdf.setDash(4, 4)
        pdf.line(1 * cm, height / 2, width - 1 * cm, height / 2)
        pdf.restoreState()
        pdf.showPage()
    pdf.save()
    return buffer.getvalue()
