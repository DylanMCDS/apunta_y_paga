"""Staff management (invite by phone, role, PIN) and the large-charge PIN confirmation (idea §6.0.6, §6.6)."""

import base64
import hmac
import json
import re
import time

from sqlmodel import Session, select

from app import db
from app.services import staff_auth

CONFIRM_COOKIE = "apy_pin_ok"
CONFIRM_TTL = 300
PIN_RE = re.compile(r"^\d{4,6}$")


class PersonalError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


def list_personal(session: Session, negocio_id: int) -> list[db.PersonalT]:
    return list(
        session.exec(
            select(db.PersonalT)
            .where(db.PersonalT.negocio_id == negocio_id, db.PersonalT.activo)
            .order_by(db.PersonalT.id)
        )
    )


def _phone_taken(session: Session, telefono: str, except_id: int | None = None) -> bool:
    found = session.exec(
        select(db.PersonalT).where(
            db.PersonalT.telefono == telefono, db.PersonalT.activo
        )
    ).all()
    return any(p.id != except_id for p in found)


def invite(
    session: Session, negocio_id: int, nombre: str, telefono: str, rol: str, pin: str
) -> db.PersonalT:
    phone = staff_auth.normalize_phone(telefono)
    if len(phone) != 10:
        raise PersonalError(422, "El teléfono debe tener 10 dígitos")
    if rol not in staff_auth.ROLES:
        raise PersonalError(422, "Rol inválido")
    if not PIN_RE.match(pin):
        raise PersonalError(422, "El PIN debe tener de 4 a 6 dígitos")
    if not nombre.strip():
        raise PersonalError(422, "Falta el nombre")
    if _phone_taken(session, phone):
        raise PersonalError(422, "Ese teléfono ya tiene acceso")
    persona = db.PersonalT(
        negocio_id=negocio_id,
        nombre=nombre.strip(),
        telefono=phone,
        rol=rol,
        pin_hash=staff_auth.hash_pin(pin),
    )
    session.add(persona)
    session.commit()
    session.refresh(persona)
    return persona


def _get(session: Session, negocio_id: int, personal_id: int) -> db.PersonalT:
    persona = session.get(db.PersonalT, personal_id)
    if persona is None or persona.negocio_id != negocio_id or not persona.activo:
        raise PersonalError(404, "No existe esa persona")
    return persona


def _owners(session: Session, negocio_id: int) -> int:
    return len([p for p in list_personal(session, negocio_id) if p.rol == "dueño"])


def update(
    session: Session,
    negocio_id: int,
    personal_id: int,
    nombre: str | None,
    rol: str | None,
    pin: str | None,
) -> db.PersonalT:
    persona = _get(session, negocio_id, personal_id)
    if rol is not None:
        if rol not in staff_auth.ROLES:
            raise PersonalError(422, "Rol inválido")
        if persona.rol == "dueño" and rol != "dueño" and _owners(session, negocio_id) < 2:
            raise PersonalError(409, "Debe quedar al menos un dueño")
        persona.rol = rol
    if pin is not None:
        if not PIN_RE.match(pin):
            raise PersonalError(422, "El PIN debe tener de 4 a 6 dígitos")
        persona.pin_hash = staff_auth.hash_pin(pin)
    if nombre is not None and nombre.strip():
        persona.nombre = nombre.strip()
    session.add(persona)
    session.commit()
    session.refresh(persona)
    return persona


def deactivate(session: Session, negocio_id: int, personal_id: int) -> None:
    persona = _get(session, negocio_id, personal_id)
    if persona.rol == "dueño" and _owners(session, negocio_id) < 2:
        raise PersonalError(409, "Debe quedar al menos un dueño")
    persona.activo = False
    session.add(persona)
    session.commit()


# --- large-charge PIN -----------------------------------------------------


def pin_threshold(negocio: db.NegocioT | None) -> int | None:
    value = (negocio.config_json or {}).get("pin_sobre_monto") if negocio else None
    return int(value) if isinstance(value, int) and value > 0 else None


def needs_pin(negocio: db.NegocioT | None, monto_cents: int) -> bool:
    threshold = pin_threshold(negocio)
    return threshold is not None and monto_cents > threshold


def sign_confirmation(personal_id: int, now: float | None = None) -> str | None:
    key = staff_auth._key()
    if key is None:
        return None
    exp = int((now if now is not None else time.time()) + CONFIRM_TTL)
    body = base64.urlsafe_b64encode(
        json.dumps({"p": personal_id, "e": exp, "k": "pin"}, separators=(",", ":")).encode()
    ).decode()
    return f"{body}.{staff_auth._mac(key, body)}"


def read_confirmation(value: str | None, now: float | None = None) -> int | None:
    key = staff_auth._key()
    if key is None or not value or "." not in value:
        return None
    body, _, mac = value.rpartition(".")
    if not hmac.compare_digest(staff_auth._mac(key, body), mac):
        return None
    try:
        payload = json.loads(base64.urlsafe_b64decode(body.encode()))
        if payload["k"] != "pin" or payload["e"] < (now if now is not None else time.time()):
            return None
        return int(payload["p"])
    except (ValueError, KeyError, TypeError):
        return None
