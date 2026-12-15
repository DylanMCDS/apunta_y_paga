"""APY-093: emit the CFDI for the caller's OWN paid share of a table. Money in integer cents.

Gates, in order: table exists; caller is an active participant; table is PAGADA/CERRADA
(refused before paid); fiscal data valid and stored encrypted; caller has a PAGADO cobro.
"""

from sqlmodel import Session, select

from app import db
from app.services import mesa
from app.services.factura import datos as datos_svc
from app.services.factura.datos import DatosFiscales
from app.services.factura.pac import PacPort
from app.services.ticket import PAID


class FacturaRefused(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


def facturar(
    session: Session,
    sesion_id: int,
    cliente_id: int,
    pac: PacPort,
    fiscal: DatosFiscales | None = None,
) -> dict:
    sesion = session.get(db.SesionT, sesion_id)
    if sesion is None:
        raise FacturaRefused(404, "Sesión no encontrada")
    yo = mesa.participante_of(session, sesion_id, cliente_id)
    if yo is None or yo.estado != "activo":
        raise FacturaRefused(403, "No participas en esta mesa")
    if sesion.estado not in PAID:
        raise FacturaRefused(409, "Puedes facturar cuando la cuenta esté pagada")
    lugar = session.get(db.LugarT, sesion.lugar_id)
    negocio_id = lugar.negocio_id
    if fiscal is not None:
        datos_svc.guardar(session, cliente_id, negocio_id, fiscal)
    cobro = session.exec(
        select(db.CobroT)
        .where(
            db.CobroT.sesion_id == sesion_id,
            db.CobroT.participante_id == yo.id,
            db.CobroT.estado == "PAGADO",
        )
        .order_by(db.CobroT.id.desc())
    ).first()
    if cobro is None:
        raise FacturaRefused(409, "No tienes un cobro pagado en esta mesa")
    datos = datos_svc.leer(session, cliente_id, negocio_id)
    if datos is None:
        raise FacturaRefused(422, "Faltan tus datos fiscales: RFC | Razón social | Régimen | CP")
    stamp = pac.stamp(datos, cobro.monto, f"cobro-{cobro.id}")
    return {
        "sesion_id": sesion_id,
        "monto_cents": cobro.monto,
        "uuid": stamp.uuid,
        "pdf_url": stamp.pdf_url,
        "xml_url": stamp.xml_url,
        "demo_data": stamp.demo_data,
    }
