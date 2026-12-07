from typing import Annotated

from fastapi import APIRouter, Depends
from sqlmodel import Session

from app import db

router = APIRouter()


def get_session():
    with Session(db.get_engine()) as session:
        yield session


def get_pey():
    raise NotImplementedError


@router.post("/internal/reconciliar")
def reconciliar(
    session: Annotated[Session, Depends(get_session)], pey: Annotated[object, Depends(get_pey)]
) -> dict:
    return {}
