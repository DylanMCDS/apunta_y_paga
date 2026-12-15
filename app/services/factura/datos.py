"""APY-093: a customer's fiscal data for one business, encrypted at rest (server-only).

The blob is Fernet via services/pey/llaves (ENCRYPTION_KEY). Without the key nothing is stored.
"""

import json
import re
from dataclasses import dataclass

from sqlmodel import Session, select

from app import db
from app.services.pey import llaves

# SAT RFC: persona física 13 chars (4 letters), persona moral 12 chars (3 letters); uppercase only.
RFC_RE = re.compile(r"^[A-ZÑ&]{3,4}\d{6}[A-Z0-9]{3}$")
REGIMEN_RE = re.compile(r"^\d{3}$")
CP_RE = re.compile(r"^\d{5}$")
RAZON_MAX = 254


class DatosInvalidos(Exception):
    pass


@dataclass(frozen=True)
class DatosFiscales:
    rfc: str
    razon_social: str
    regimen_fiscal: str
    cp: str


def validar(rfc: str, razon_social: str, regimen_fiscal: str, cp: str) -> DatosFiscales:
    rfc = (rfc or "").strip()
    razon = (razon_social or "").strip()
    regimen = (regimen_fiscal or "").strip()
    cp = (cp or "").strip()
    if not RFC_RE.match(rfc):
        raise DatosInvalidos("RFC inválido: 12 o 13 caracteres en mayúsculas")
    if not razon or len(razon) > RAZON_MAX:
        raise DatosInvalidos("Razón social requerida")
    if not REGIMEN_RE.match(regimen):
        raise DatosInvalidos("Régimen fiscal: 3 dígitos")
    if not CP_RE.match(cp):
        raise DatosInvalidos("Código postal: 5 dígitos")
    return DatosFiscales(rfc=rfc, razon_social=razon, regimen_fiscal=regimen, cp=cp)


def _fila(session: Session, cliente_id: int, negocio_id: int) -> db.ClienteNegocioT | None:
    return session.exec(
        select(db.ClienteNegocioT).where(
            db.ClienteNegocioT.cliente_id == cliente_id,
            db.ClienteNegocioT.negocio_id == negocio_id,
        )
    ).first()


def guardar(session: Session, cliente_id: int, negocio_id: int, datos: DatosFiscales) -> None:
    """Encrypt and store. Raises llaves.LlavesError when ENCRYPTION_KEY is missing (fail closed)."""
    blob = llaves.encrypt(json.dumps(datos.__dict__, ensure_ascii=False))
    fila = _fila(session, cliente_id, negocio_id)
    if fila is None:
        fila = db.ClienteNegocioT(cliente_id=cliente_id, negocio_id=negocio_id)
    fila.datos_factura_cifrados = blob
    session.add(fila)
    session.commit()


def leer(session: Session, cliente_id: int, negocio_id: int) -> DatosFiscales | None:
    fila = _fila(session, cliente_id, negocio_id)
    if fila is None or not fila.datos_factura_cifrados:
        return None
    return DatosFiscales(**json.loads(llaves.decrypt(fila.datos_factura_cifrados)))
