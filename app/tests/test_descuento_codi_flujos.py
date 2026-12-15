"""APY-134: the CoDi discount follows the payment method. Fake data only (demo_data)."""

from sqlmodel import Session, select

from app import db
from app.services import escalera, pago_manual, ticket
from app.tests.test_descuento_codi import set_pct
from app.tests.test_escalera import cobros_of, env, send_pushes  # noqa: F401 - shared fixture

GROSS = 10120  # 2 x $92.00 + 10% tip, split in two
DISCOUNT = 1012  # 10% CoDi discount per share


def net_discount(engine, cobro_ids):
    """What the ledger still counts as CoDi discount on these cobros (reversals included)."""
    with Session(engine) as s:
        rows = s.exec(
            select(db.MovimientoT.monto).where(
                db.MovimientoT.cobro_id.in_(cobro_ids),
                db.MovimientoT.tipo == "ajuste",
                db.MovimientoT.actor == "descuento_codi",
            )
        ).all()
    return sum(rows)


def test_link_switch_drops_codi_discount(env):  # noqa: F811
    engine, pey = env
    set_pct(engine, 10)
    send_pushes(engine, pey, age_s=escalera.EXPIRA_SEG + 5)
    push = cobros_of(engine, 1)[0]
    assert push.monto == GROSS - DISCOUNT  # the push carries the discount
    with Session(engine) as s:
        escalera.escalate(s, 1, 1, pey)
    old, link = cobros_of(engine, 1)
    assert link.metodo == "link"
    assert link.monto + link.propina == GROSS  # the link is not CoDi: full price
    asked = [c.amount_cents for c in pey.charges.values() if c.metodo == "link"]
    assert asked == [GROSS]
    assert net_discount(engine, [old.id, link.id]) == 0  # nobody counts the dead push discount
    assert net_discount(engine, [c.id for c in cobros_of(engine, 2)]) == DISCOUNT  # untouched


def test_cash_switch_drops_codi_discount(env):  # noqa: F811
    engine, pey = env
    set_pct(engine, 10)
    send_pushes(engine, pey, age_s=escalera.EXPIRA_SEG + 5)
    push = cobros_of(engine, 1)[0]
    with Session(engine) as s:
        s.add(db.PersonalT(id=1, negocio_id=1, nombre="Operadora"))
        s.get(db.CobroT, push.id).estado = "EXPIRADO"  # the push can no longer be paid
        s.commit()
        paid = pago_manual.mark_paid(s, push.id, "efectivo", negocio_id=1, personal_id=1)
        assert paid.monto + paid.propina == GROSS
        pagado = s.exec(
            select(db.MovimientoT.monto).where(
                db.MovimientoT.cobro_id == push.id, db.MovimientoT.tipo == "cobro_pagado"
            )
        ).one()
    assert pagado == GROSS
    assert net_discount(engine, [push.id]) == 0


def test_ticket_shows_descuento_codi_line(env):  # noqa: F811
    engine, pey = env
    set_pct(engine, 10)
    send_pushes(engine, pey)
    with Session(engine) as s:
        for c in s.exec(select(db.CobroT)):
            c.estado = "PAGADO"
        s.get(db.SesionT, 1).estado = "PAGADA"
        s.commit()
        t = ticket.build_ticket(s, 1)
    assert t["descuento_codi"] == {"etiqueta": "Descuento CoDi", "monto_cents": 2 * DISCOUNT}
    assert t["total_cents"] == t["subtotal_cents"] + t["propina_cents"] - 2 * DISCOUNT


def test_ticket_without_discount_is_unchanged(env):  # noqa: F811
    engine, pey = env
    send_pushes(engine, pey)
    with Session(engine) as s:
        for c in s.exec(select(db.CobroT)):
            c.estado = "PAGADO"
        s.get(db.SesionT, 1).estado = "PAGADA"
        s.commit()
        t = ticket.build_ticket(s, 1)
    assert "descuento_codi" not in t


def test_late_push_payment_after_link_settles_with_the_discount(env):  # noqa: F811
    from app.services.pey.webhook import Payment

    engine, pey = env
    set_pct(engine, 10)
    send_pushes(engine, pey, age_s=escalera.EXPIRA_SEG + 5)
    with Session(engine) as s:
        escalera.escalate(s, 1, 1, pey)
    old, link = cobros_of(engine, 1)
    with Session(engine) as s:
        events = escalera.apply_payment(s, 1, Payment(old.pey_referencia, GROSS - DISCOUNT))
        s.commit()
    assert events
    old, link = cobros_of(engine, 1)
    assert link.estado == "PAGADO" and link.monto == GROSS - DISCOUNT
    assert net_discount(engine, [old.id, link.id]) == DISCOUNT
