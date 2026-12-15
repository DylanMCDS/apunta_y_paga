"""Real OTP (IDEA.md §6.1, §16.2): 6-digit code, hashed, 5 min TTL, rate limits, CAPTCHA after 3 failures.

State is in memory (one process): a restart invalidates pending codes, which only asks the user to resend.
Without a provider (no SMS and no WhatsApp template) the labeled simulated code stays (IDEA.md §7).
"""

import hashlib
import hmac
import logging
import secrets
import time
from collections import defaultdict, deque
from typing import Protocol

import httpx

from app.config import get_settings

log = logging.getLogger(__name__)

OTP_DEMO_CODE = "123456"  # demo_data: only valid while no provider is configured
CODE_TTL = 300  # seconds
WINDOW = 600  # seconds, rate-limit window
MAX_SENDS_PER_NUMBER = 3
MAX_SENDS_PER_IP = 10
MAX_SENDS_PER_BUSINESS = 60
MAX_FAILURES = 3  # wrong codes before a CAPTCHA token is required

_PEPPER = secrets.token_bytes(16)  # per process: a leaked hash cannot be replayed elsewhere
_codes: dict[str, tuple[str, float]] = {}  # phone -> (hash, expires_at)
_failures: dict[str, int] = defaultdict(int)
_sends: dict[tuple[str, str], deque] = defaultdict(deque)  # (scope, key) -> send times


class SmsPort(Protocol):
    def send_sms(self, to: str, text: str) -> None: ...


class CaptchaPort(Protocol):
    def verify(self, token: str) -> bool: ...


class FakeSms:
    """Records sends, never calls a provider."""

    def __init__(self):
        self.sent: list[tuple[str, str]] = []

    def send_sms(self, to: str, text: str) -> None:
        self.sent.append((to, text))


class FakeCaptcha:
    def __init__(self, valid: str = "captcha-ok"):
        self.valid = valid

    def verify(self, token: str) -> bool:
        return hmac.compare_digest(token, self.valid)


class TurnstileCaptcha:
    """Cloudflare Turnstile siteverify. Fails closed on any error."""

    URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"

    def __init__(self, secret: str):
        self.secret = secret

    def verify(self, token: str) -> bool:
        try:
            r = httpx.post(self.URL, data={"secret": self.secret, "response": token}, timeout=5)
            return r.status_code == 200 and r.json().get("success") is True
        except (httpx.HTTPError, ValueError):
            log.warning("captcha verification failed to run")
            return False


class RateLimited(Exception):
    pass


class CaptchaRequired(Exception):
    pass


def reset() -> None:
    _codes.clear()
    _failures.clear()
    _sends.clear()


def _now() -> float:
    return time.time()


def _hash(phone: str, code: str) -> str:
    return hmac.new(_PEPPER, f"{phone}:{code}".encode(), hashlib.sha256).hexdigest()


def provider_configured() -> bool:
    s = get_settings()
    return bool(s.whatsapp_otp_template or (s.sms_provider and s.sms_api_key))


def _hit(scope: str, key: str, limit: int) -> None:
    times = _sends[(scope, key)]
    cutoff = _now() - WINDOW
    while times and times[0] < cutoff:
        times.popleft()
    if len(times) >= limit:
        raise RateLimited(scope)
    times.append(_now())


def issue(phone: str, ip: str, business: str | None = None) -> str:
    """Rate-limits, then creates and stores (hashed) a fresh code; returns it to be sent once."""
    _hit("number", phone, MAX_SENDS_PER_NUMBER)
    _hit("ip", ip, MAX_SENDS_PER_IP)
    if business:
        _hit("business", business, MAX_SENDS_PER_BUSINESS)
    code = f"{secrets.randbelow(10**6):06d}"
    _codes[phone] = (_hash(phone, code), _now() + CODE_TTL)
    return code


def check(phone: str, code: str | None, captcha: CaptchaPort | None = None, captcha_token: str | None = None) -> bool:
    """True when `code` is valid for `phone`. Without a provider only the simulated code passes.

    Raises CaptchaRequired after MAX_FAILURES wrong codes until a valid token comes in.
    """
    if not provider_configured():
        return code == OTP_DEMO_CODE
    if _failures[phone] >= MAX_FAILURES and not (
        captcha_token and captcha is not None and captcha.verify(captcha_token)
    ):
        raise CaptchaRequired(phone)
    stored = _codes.get(phone)
    ok = (
        code is not None
        and stored is not None
        and stored[1] > _now()
        and hmac.compare_digest(stored[0], _hash(phone, code))
    )
    if ok:
        _codes.pop(phone, None)  # single use
        _failures.pop(phone, None)
        return True
    _failures[phone] += 1
    return False
