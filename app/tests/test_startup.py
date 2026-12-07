import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect
from sqlmodel import Session, create_engine, select

from app import db
from app.config import get_settings
from app.main import app


@pytest.fixture
def database(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'startup.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.delenv("SEED_DEMO", raising=False)
    get_settings.cache_clear()
    yield create_engine(url)
    get_settings.cache_clear()


def _start() -> None:
    with TestClient(app):
        pass


def test_startup_creates_tables_on_empty_database(database):
    _start()
    tables = set(inspect(database).get_table_names())
    assert {"letrero", "negocio", "demo_seed_row"} <= tables


def test_startup_create_all_is_idempotent(database):
    _start()
    _start()
    assert "letrero" in inspect(database).get_table_names()


def test_startup_seeds_el_fogon_when_seed_demo_set_and_db_empty(database, monkeypatch):
    monkeypatch.setenv("SEED_DEMO", "1")
    get_settings.cache_clear()
    _start()
    _start()
    with Session(database) as session:
        negocios = session.exec(select(db.NegocioT)).all()
    assert [n.id for n in negocios] == [1]


def test_startup_does_not_seed_when_flag_unset(database):
    _start()
    with Session(database) as session:
        assert session.exec(select(db.NegocioT)).all() == []
