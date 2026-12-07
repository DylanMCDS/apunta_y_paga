"""Fixture name -> schema. Frontend tasks copy these JSON shapes into their mocks."""

from app.schemas import (
    CobroResponse,
    CuentaResponse,
    MapaResponse,
    MesaResponse,
    WebhookEvent,
    WsEventsFixture,
)

FIXTURE_SCHEMAS = {
    "mapa": MapaResponse,
    "mesa": MesaResponse,
    "cuenta": CuentaResponse,
    "cobro": CobroResponse,
    "webhook_event": WebhookEvent,
    "ws_events": WsEventsFixture,
}
