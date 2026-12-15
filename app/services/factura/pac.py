"""APY-093: PAC port (stamps a CFDI and returns its links) and FakePac for tests and demo.

FakePac results are always demo_data=True. No real PAC adapter exists yet: any PAC_PROVIDER
other than "fake" fails closed.
"""

import uuid
from dataclasses import dataclass
from typing import Protocol

from app.config import get_settings
from app.services.factura.datos import DatosFiscales

DEMO_NS = uuid.UUID("6f1c2a52-0000-4000-8000-0000000093c1")


class PacNoConfigurado(Exception):
    pass


@dataclass(frozen=True)
class StampResult:
    uuid: str
    pdf_url: str
    xml_url: str
    demo_data: bool


class PacPort(Protocol):
    def stamp(self, datos: DatosFiscales, monto_cents: int, referencia: str) -> StampResult: ...


class FakePac:
    """Deterministic: the same referencia returns the same UUID (no double stamp in demo)."""

    def stamp(self, datos: DatosFiscales, monto_cents: int, referencia: str) -> StampResult:
        folio = str(uuid.uuid5(DEMO_NS, f"{referencia}|{datos.rfc}|{monto_cents}"))
        return StampResult(
            uuid=folio,
            pdf_url=f"/demo/cfdi/{folio}.pdf",
            xml_url=f"/demo/cfdi/{folio}.xml",
            demo_data=True,
        )


def get_pac() -> PacPort:
    provider = get_settings().pac_provider.strip().lower()
    if provider == "fake":
        return FakePac()
    if not provider:
        raise PacNoConfigurado("PAC no configurado (PAC_PROVIDER)")
    raise PacNoConfigurado(f"proveedor PAC no implementado: {provider}")
