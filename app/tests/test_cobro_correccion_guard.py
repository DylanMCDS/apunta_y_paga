"""APY-129: one guard serializes corrections and charging on SQLite (FOR UPDATE is ignored there)."""

import threading
from datetime import UTC, datetime

import pytest
from sqlmodel import Session, create_engine, select

from app import db
from app.services import auditoria, cobros, correcciones
from app.services.pey.client import PeyUncertain
from app.services.pey.fake import FakePey
from app.services.seed import seed_database

TOTAL = 3 * 1000 + 500


@pytest.fixture
def ctx(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'guard.db'}")
    db.init_db(engine)
    seed_database(engine)
    with Session(engine) as session:
        negocio = session.exec(select(db.NegocioT)).first()
        mesa = session.exec(select(db.LugarT).where(db.LugarT.nombre == "Mesa 4")).one()
        cuenta = db.SesionT(lugar_id=mesa.id, estado="CUENTA_PEDIDA", abierta_en=datetime.now(UTC))
        personal = db.PersonalT(negocio_id=negocio.id, nombre="Mesero demo")
        cliente = db.ClienteT(telefono_e164="+520000000001", verificado_en=datetime.now(UTC))
        session.add_all([cuenta, personal, cliente])
        session.commit()
        producto = session.exec(select(db.ProductoT)).first()
        pastor = db.CargoT(
            sesion_id=cuenta.id, producto_id=producto.id, cantidad=3, precio_unitario_congelado=1000
        )
        otro = db.CargoT(
            sesion_id=cuenta.id, producto_id=producto.id, cantidad=1, precio_unitario_congelado=500
        )
        session.add_all([pastor, otro, db.ParticipanteT(sesion_id=cuenta.id, cliente_id=cliente.id)])
        session.commit()
        ids = {"sesion": cuenta.id, "personal": personal.id, "pastor": pastor.id}
    try:
        yield engine, ids
    finally:
        engine.dispose()


def _correct(engine, ids, cantidad=1):
    with Session(engine) as session:
        return correcciones.cancelar_cargo(session, ids["pastor"], ids["personal"], cantidad, "x")


def _charge(engine, ids, pey):
    with Session(engine) as session:
        return cobros.charge_session(session, ids["sesion"], pey, None)


def _estado(engine, ids):
    with Session(engine) as session:
        return session.get(db.SesionT, ids["sesion"]).estado


def test_correction_first_blocks_charge_stale_amount(ctx):
    """A correction paused after its state check holds the guard: charging waits and bills 2500."""
    engine, ids = ctx
    inside, release = threading.Event(), threading.Event()
    real = auditoria.registrar

    def paused(*a, **kw):
        inside.set()
        release.wait(5)
        return real(*a, **kw)

    auditoria.registrar = paused
    pey = FakePey()
    out = {}
    try:
        t1 = threading.Thread(target=lambda: _correct(engine, ids))
        t1.start()
        assert inside.wait(5)
        t2 = threading.Thread(target=lambda: out.setdefault("r", _charge(engine, ids, pey)))
        t2.start()
        t2.join(0.5)
        assert t2.is_alive(), "charging must wait for the in-flight correction"
        release.set()
        t1.join(5)
        t2.join(5)
    finally:
        auditoria.registrar = real
    assert [c.amount_cents for c in pey.charges.values()] == [TOTAL - 1000]
    assert out["r"].cobros


def test_charge_first_refuses_late_correction(ctx):
    """Once charging read the cargos, a correction is refused and the cargo stays untouched."""
    engine, ids = ctx
    seen = {}

    class Spy(FakePey):
        def create_charge(self, req):
            try:
                _correct(engine, ids)
            except correcciones.CorreccionRefused as e:
                seen["status"] = e.status
            return super().create_charge(req)

    pey = Spy()
    _charge(engine, ids, pey)
    assert seen["status"] == 409
    assert [c.amount_cents for c in pey.charges.values()] == [TOTAL]
    with Session(engine) as session:
        assert session.get(db.CargoT, ids["pastor"]).cantidad == 3


def test_fake_receives_current_amount(ctx):
    """A correction that committed before charging is what the Fake is asked to charge."""
    engine, ids = ctx
    _correct(engine, ids, cantidad=2)
    pey = FakePey()
    _charge(engine, ids, pey)
    assert [c.amount_cents for c in pey.charges.values()] == [TOTAL - 2000]


def test_pey_uncertain_keeps_account_frozen(ctx):
    """pey may have sent the push: the account stays COBRANDO, no correction until reconciled."""

    class Timeout(FakePey):
        def create_charge(self, req):
            raise PeyUncertain("timeout")

    result = _charge(*ctx, Timeout())
    engine, ids = ctx
    assert result.fallidos and not result.cobros
    assert _estado(engine, ids) == "COBRANDO"
    with pytest.raises(correcciones.CorreccionRefused) as e:
        _correct(engine, ids)
    assert e.value.status == 409
