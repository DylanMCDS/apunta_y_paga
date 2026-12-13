"""Append-only audit trail (idea §16.2). The table rejects updates and deletes in db.py."""

from sqlmodel import Session

from app import db


def registrar(
    session: Session, negocio_id: int, actor: str, accion: str, detalle: dict | None = None
) -> db.AuditoriaT:
    """Add one audit row to `session`; the caller commits with its own transaction."""
    row = db.AuditoriaT(
        negocio_id=negocio_id, actor=actor, accion=accion, detalle=detalle or {}
    )
    session.add(row)
    return row
