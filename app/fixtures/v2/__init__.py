"""v2 fixture name -> schema (kept apart from app/fixtures/*.json, whose set test_contract pins)."""

from app.schemas.v2 import AlertaFixture, PedidoFixture, PersonalFixture

FIXTURE_SCHEMAS_V2 = {
    "pedido": PedidoFixture,
    "alerta": AlertaFixture,
    "personal": PersonalFixture,
}
