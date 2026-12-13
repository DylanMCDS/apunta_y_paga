"""Staff login (phone + PIN), signed cookie and role rules (idea §6.0.6, §16.1-16.2).

Stdlib only: scrypt for the PIN hash, HMAC-SHA256 for the cookie. The cookie carries
personal_id, negocio_id, rol and an expiry; a deactivated employee keeps access until it expires.
"""

import base64
import hashlib
import hmac
import json
import re
import secrets
import time
from dataclasses import dataclass

from app.config import get_settings

COOKIE = "apy_staff"
TTL_SECONDS = 8 * 3600
MAX_FAILURES = 5
LOCKOUT_SECONDS = 300
ROLES = ("dueño", "encargado", "operador")
MANAGERS = ("dueño", "encargado")

_SCRYPT = {"n": 2**14, "r": 8, "p": 1}
_DUMMY_HASH = (
    ""  # filled lazily: verify against it when the phone is unknown (same cost)
)


@dataclass(frozen=True)
class Principal:
    personal_id: int
    negocio_id: int
    rol: str


def hash_pin(pin: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(pin.encode(), salt=salt, **_SCRYPT)
    return f"scrypt${salt.hex()}${digest.hex()}"


def verify_pin(pin: str, stored: str | None) -> bool:
    global _DUMMY_HASH
    if not _DUMMY_HASH:
        _DUMMY_HASH = hash_pin(secrets.token_hex(8))
    candidate = stored if stored and stored.startswith("scrypt$") else _DUMMY_HASH
    _, salt, digest = candidate.split("$")
    got = hashlib.scrypt(pin.encode(), salt=bytes.fromhex(salt), **_SCRYPT)
    return hmac.compare_digest(got.hex(), digest) and candidate is stored


def normalize_phone(raw: str) -> str:
    digits = re.sub(r"\D", "", raw)
    return digits[-10:]


# --- cookie ---------------------------------------------------------------


def _key() -> bytes | None:
    secret = get_settings().session_secret
    return secret.encode() if secret else None


def _mac(key: bytes, body: str) -> str:
    return hmac.new(key, body.encode(), hashlib.sha256).hexdigest()


def sign_session(principal: Principal, now: float | None = None) -> str | None:
    key = _key()
    if key is None:
        return None
    exp = int((now if now is not None else time.time()) + TTL_SECONDS)
    payload = {
        "p": principal.personal_id,
        "n": principal.negocio_id,
        "r": principal.rol,
        "e": exp,
    }
    body = base64.urlsafe_b64encode(
        json.dumps(payload, separators=(",", ":")).encode()
    ).decode()
    return f"{body}.{_mac(key, body)}"


def read_session(value: str | None, now: float | None = None) -> Principal | None:
    key = _key()
    if key is None or not value or "." not in value:
        return None
    body, _, mac = value.rpartition(".")
    if not hmac.compare_digest(_mac(key, body), mac):
        return None
    try:
        payload = json.loads(base64.urlsafe_b64decode(body.encode()))
        if (
            payload["e"] < (now if now is not None else time.time())
            or payload["r"] not in ROLES
        ):
            return None
        return Principal(int(payload["p"]), int(payload["n"]), str(payload["r"]))
    except (ValueError, KeyError, TypeError):
        return None


# --- rate limit (per process; Redis is APY-068) ---------------------------

_failures: dict[str, list[float]] = {}


def reset_rate_limits() -> None:
    _failures.clear()


def _recent(key: str, now: float) -> list[float]:
    kept = [t for t in _failures.get(key, []) if now - t < LOCKOUT_SECONDS]
    _failures[key] = kept
    return kept


def is_locked(keys: list[str], now: float | None = None) -> bool:
    now = now if now is not None else time.time()
    return any(len(_recent(k, now)) >= MAX_FAILURES for k in keys)


def record_failure(keys: list[str], now: float | None = None) -> None:
    now = now if now is not None else time.time()
    for k in keys:
        _recent(k, now).append(now)


def clear_failures(keys: list[str]) -> None:
    for k in keys:
        _failures.pop(k, None)


# --- path rules (used by the middleware) ----------------------------------

_STAFF_PATH = re.compile(
    r"^/(negocio(/|$)|internal/|ws/negocio$|menu/|productos/|pedidos(/|$)|reportes/"
    r"|sesiones/\d+/(cargos|cobrar)$|sesiones/\d+/cobros/|cobros/\d+/(marcar-pagado|devolver)$)"
)
_ALWAYS_MANAGER = re.compile(r"^/(cobros/\d+/devolver$|negocio/personal)")
_WRITE_MANAGER = re.compile(r"^/(menu|productos)/")


def _strip_api(path: str) -> str:
    return path[4:] if path.startswith("/api/") else path


def is_staff_path(path: str) -> bool:
    return bool(_STAFF_PATH.match(_strip_api(path)))


def required_roles(path: str, method: str) -> tuple[str, ...]:
    """Roles allowed on a staff path: managers only for refunds, staff admin and menu writes."""
    p = _strip_api(path)
    if _ALWAYS_MANAGER.match(p) or (
        _WRITE_MANAGER.match(p) and method not in ("GET", "HEAD")
    ):
        return MANAGERS
    return ROLES
