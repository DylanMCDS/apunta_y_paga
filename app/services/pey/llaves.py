"""Per-business pey API key and webhook secret, encrypted at rest (idea §6.0.2, §16.2)."""

from cryptography.fernet import Fernet, InvalidToken
from sqlmodel import Session

from app import db
from app.config import get_settings
from app.services import auditoria
from app.services.pey.client import PeyClient


class LlavesError(Exception):
    """ENCRYPTION_KEY missing or invalid, or a stored value cannot be decrypted."""


def _fernet() -> Fernet:
    key = get_settings().encryption_key
    if not key:
        raise LlavesError("ENCRYPTION_KEY no configurada")
    try:
        return Fernet(key.encode())
    except ValueError as e:
        raise LlavesError("ENCRYPTION_KEY inválida") from e


def encrypt(value: str) -> str:
    return _fernet().encrypt(value.encode()).decode()


def decrypt(token: str) -> str:
    try:
        return _fernet().decrypt(token.encode()).decode()
    except InvalidToken as e:
        raise LlavesError("no se pudo descifrar la llave") from e


def last4(value: str) -> str:
    return value[-4:]


def guardar(
    session: Session, negocio_id: int, api_key: str, webhook_secret: str, actor: str
) -> db.NegocioT | None:
    """Store both values encrypted and audit it; rotation when a key already existed.

    The audit detail carries only the last 4 chars, never a value. Caller commits.
    """
    negocio = session.get(db.NegocioT, negocio_id)
    if negocio is None:
        return None
    rotar = bool(negocio.pey_key_enc or negocio.webhook_secret_enc)
    negocio.pey_key_enc = encrypt(api_key)
    negocio.webhook_secret_enc = encrypt(webhook_secret)
    session.add(negocio)
    auditoria.registrar(
        session,
        negocio_id,
        actor,
        "pey.llaves.rotar" if rotar else "pey.llaves.guardar",
        {
            "api_key_ultimos4": last4(api_key),
            "webhook_secret_ultimos4": last4(webhook_secret),
        },
    )
    return negocio


def get_pey(session: Session, negocio_id: int) -> PeyClient | None:
    """Client with the business key; falls back to PEY_API_KEY; None when neither exists."""
    settings = get_settings()
    negocio = session.get(db.NegocioT, negocio_id)
    if negocio is not None and negocio.pey_key_enc:
        return PeyClient(decrypt(negocio.pey_key_enc), settings.pey_base_url)
    if settings.pey_api_key:
        return PeyClient(settings.pey_api_key, settings.pey_base_url)
    return None


def webhook_secret(session: Session, negocio_id: int) -> str:
    """The business's own webhook secret, else the env-wide PEY_WEBHOOK_SECRET."""
    negocio = session.get(db.NegocioT, negocio_id)
    if negocio is not None and negocio.webhook_secret_enc:
        return decrypt(negocio.webhook_secret_enc)
    return get_settings().pey_webhook_secret
