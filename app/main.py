import importlib
import pkgutil
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from sqlmodel import Session, select

from app import db, routers
from app.config import get_settings
from app.services.seed import seed_database  # registers demo_seed_row before create_all


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    engine = db.get_engine()
    db.init_db(engine)
    if get_settings().seed_demo:
        with Session(engine) as session:
            empty = session.exec(select(db.NegocioT.id)).first() is None
        if empty:
            seed_database(engine)
    yield


app = FastAPI(title="Apunta y Paga", lifespan=lifespan)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


# `routers` (not `app.routers`): the `app` variable shadows the package of the same name.
for module in pkgutil.iter_modules(routers.__path__):
    router = getattr(importlib.import_module(routers.__name__ + "." + module.name), "router", None)
    if router is not None:
        app.include_router(router)

# The frontend build is mounted last: /api/* always wins over static files.
WEB_DIST = Path(__file__).resolve().parent.parent / "web" / "dist"
if WEB_DIST.is_dir():
    app.mount("/", StaticFiles(directory=WEB_DIST, html=True), name="web")
