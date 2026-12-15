"""APY-093: "FACTURA RFC <rfc> | Razón social | Régimen | CP" over WhatsApp.

One message carries all four fields; missing or invalid fields get the expected format back.
"""

import re

from app.services.factura import servicio
from app.services.factura.datos import DatosInvalidos, validar
from app.services.factura.pac import PacNoConfigurado, get_pac
from app.services.pey.llaves import LlavesError
from app.services.whatsapp.commands import Command, Context
from app.services.whatsapp.port import public_link

FORMATO = (
    "Para facturar envía: FACTURA RFC <RFC> | Razón social | Régimen fiscal (3 dígitos)"
    " | Código postal (5 dígitos)"
)
LEAD = re.compile(r"^\s*(factura|cfdi)\b\s*", re.IGNORECASE)
RFC_LABEL = re.compile(r"^rfc\b\s*", re.IGNORECASE)


def handler(ctx: Context) -> str:
    texto = RFC_LABEL.sub("", LEAD.sub("", ctx.texto, count=1), count=1)
    partes = [p.strip() for p in texto.split("|")]
    if len(partes) != 4 or not all(partes):
        return FORMATO
    try:
        fiscal = validar(*partes)
        resultado = servicio.facturar(
            ctx.session, ctx.sesion.id, ctx.cliente.id, get_pac(), fiscal
        )
    except DatosInvalidos as e:
        return f"{e}. {FORMATO}"
    except servicio.FacturaRefused as e:
        return e.detail
    except LlavesError:
        return "No pudimos guardar tus datos fiscales: el cifrado no está configurado."
    except PacNoConfigurado:
        return "La facturación no está disponible en este momento."
    pdf = public_link(resultado["pdf_url"]) or resultado["pdf_url"]
    xml = public_link(resultado["xml_url"]) or resultado["xml_url"]
    aviso = " (demo: sin validez fiscal)" if resultado["demo_data"] else ""
    return f"Factura emitida{aviso}. PDF: {pdf} XML: {xml}"


COMMAND = Command(words=("factura", "cfdi"), priority=3, handler=handler)
