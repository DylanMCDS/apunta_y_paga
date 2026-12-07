"""Seed the illustrative El Fogón scenario without resetting demo progress."""

import argparse
import json
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import Engine, UniqueConstraint, inspect
from sqlalchemy.exc import IntegrityError
from sqlmodel import Field, Session, SQLModel, select

from app import db

FOGON = Path(__file__).resolve().parents[1] / "seed" / "fogon.json"
CATALOG_KEY = "fogon:negocio"
SESSION_KEY = "fogon:sesion"


class SeededRow(SQLModel, table=True):
    """Demo provenance keyed by fixture slot and by the shared row's identity."""

    __tablename__ = "demo_seed_row"
    __table_args__ = (UniqueConstraint("table_name", "row_id"),)

    key: str = Field(primary_key=True)
    table_name: str
    row_id: str
    demo_data: bool = True


def is_demo_data(session: Session, row: SQLModel) -> bool:
    """Look up persisted demo provenance for a business, table, or other seeded row."""
    identity = inspect(row).identity
    if identity is None:
        return False
    statement = select(SeededRow.demo_data).where(
        SeededRow.table_name == row.__tablename__,
        SeededRow.row_id == str(identity[0]),
    )
    return session.exec(statement).first() is True


def _record(session: Session, key: str, row: SQLModel) -> None:
    session.add(row)
    session.flush()
    session.add(
        SeededRow(
            key=key, table_name=row.__tablename__, row_id=str(inspect(row).identity[0])
        )
    )


def _seeded_id(session: Session, key: str) -> int:
    return int(session.get(SeededRow, key).row_id)


def _create_catalog(session: Session, data: dict) -> None:
    negocio = db.NegocioT(
        **data["negocio"], config_json={"demo_data": data["demo_data"]}
    )
    _record(session, CATALOG_KEY, negocio)

    for entry in data["mesas"]:
        mesa = db.LugarT(
            negocio_id=negocio.id,
            nombre=entry["nombre"],
            plano_x=entry["plano_x"],
            plano_y=entry["plano_y"],
        )
        number = entry["numero"]
        _record(session, f"fogon:lugar:{number}", mesa)
        letrero = db.LetreroT(
            lugar_id=mesa.id,
            qr_token=entry["qr_token"],
            marker_id=entry["marker_id"],
        )
        _record(session, f"fogon:letrero:{number}", letrero)

    for entry in data["menu"]:
        attributes = {name: value for name, value in entry.items() if name != "clave"}
        producto = db.ProductoT(negocio_id=negocio.id, **attributes)
        _record(session, f"fogon:producto:{entry['clave']}", producto)


def _open_demo_session(session: Session, data: dict) -> None:
    example = data["sesion"]
    now = datetime.now(UTC)
    mesa_id = _seeded_id(session, f"fogon:lugar:{example['mesa']}")
    sesion = db.SesionT(lugar_id=mesa_id, abierta_en=now)
    _record(session, SESSION_KEY, sesion)

    for entry in example["clientes"]:
        cliente = db.ClienteT(**entry, verificado_en=now)
        name = entry["nombre_opcional"]
        _record(session, f"fogon:cliente:{name}", cliente)
        participante = db.ParticipanteT(sesion_id=sesion.id, cliente_id=cliente.id)
        _record(session, f"fogon:participante:{name}", participante)

    for entry in data["menu"]:
        product = entry["clave"]
        cargo = db.CargoT(
            sesion_id=sesion.id,
            producto_id=_seeded_id(session, f"fogon:producto:{product}"),
            cantidad=example["pedido"][product],
            precio_unitario_congelado=entry["precio_base"],
        )
        _record(session, f"fogon:cargo:{product}", cargo)


def _seed_once(
    engine: Engine, key: str, populate: Callable[[Session, dict], None], data: dict
) -> None:
    with Session(engine) as session:
        if session.get(SeededRow, key) is not None:
            return
        try:
            populate(session, data)
            session.commit()
        except IntegrityError:
            session.rollback()
            # A competing run may have committed the same fixture as one transaction.
            if session.get(SeededRow, key) is None:
                raise


def seed_database(engine: Engine, *, demo_session: bool = False) -> None:
    data = json.loads(FOGON.read_text(encoding="utf-8"))
    _seed_once(engine, CATALOG_KEY, _create_catalog, data)
    if demo_session:
        _seed_once(engine, SESSION_KEY, _open_demo_session, data)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Carga los datos de demostración de El Fogón."
    )
    parser.add_argument(
        "--demo-session",
        action="store_true",
        help="Abre la Mesa 4 con Ana, Luis y el pedido de demostración.",
    )
    args = parser.parse_args()
    engine = db.get_engine()
    db.init_db(engine)
    seed_database(engine, demo_session=args.demo_session)


if __name__ == "__main__":
    main()
