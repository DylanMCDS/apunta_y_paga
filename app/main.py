import importlib
import pkgutil
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from sqlmodel import Session, select
from starlette.exceptions import HTTPException
from starlette.requests import HTTPConnection
from starlette.responses import JSONResponse, Response
from starlette.types import ASGIApp, Receive, Scope, Send

from app import db, routers
from app.config import get_settings
from app.services import staff_auth
from app.services.seed import seed_database  # registers demo_seed_row before create_all


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    engine = db.get_engine()
    db.init_db(engine)
    if get_settings().seed_demo:
        with Session(engine) as session:
            empty = session.exec(select(db.NegocioT.id)).first() is None
        if empty:
            # Fresh deploy (SQLite is ephemeral): also open the Mesa 4 demo bill so there is something to charge.
            seed_database(engine, demo_session=True)
    yield


app = FastAPI(title="Apunta y Paga", lifespan=lifespan)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


class StaffAuthMiddleware:
    """With STAFF_AUTH=1, staff paths need a valid staff cookie (401) and the right role (403)."""

    def __init__(self, inner: ASGIApp) -> None:
        self.inner = inner

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket") or not get_settings().staff_auth:
            return await self.inner(scope, receive, send)
        path = scope["path"]
        if not staff_auth.is_staff_path(path):
            return await self.inner(scope, receive, send)
        principal = staff_auth.read_session(
            HTTPConnection(scope).cookies.get(staff_auth.COOKIE)
        )
        method = scope.get("method", "GET")
        status = 401 if principal is None else 403
        if principal is None or principal.rol not in staff_auth.required_roles(
            path, method
        ):
            if scope["type"] == "websocket":
                await send({"type": "websocket.close", "code": 4401})
            else:
                detail = (
                    "Inicia sesión como personal"
                    if status == 401
                    else "Tu rol no puede hacer esto"
                )
                await JSONResponse({"detail": detail}, status_code=status)(
                    scope, receive, send
                )
            return
        scope.setdefault("state", {})["staff"] = principal
        await self.inner(scope, receive, send)


app.add_middleware(StaffAuthMiddleware)

# `routers` (not `app.routers`): the `app` variable shadows the package of the same name.
for module in pkgutil.iter_modules(routers.__path__):
    router = getattr(
        importlib.import_module(routers.__name__ + "." + module.name), "router", None
    )
    if router is not None:
        app.include_router(router)


class SPAStaticFiles(StaticFiles):
    """Client routes (/negocio, /cobrar, /l/<token>) get index.html; api/ and assets/ keep their 404."""

    async def get_response(self, path: str, scope: Scope) -> Response:
        try:
            return await super().get_response(path, scope)
        except HTTPException as exc:
            # `path` arrives normalized with the OS separator ("api\\nope" on Windows).
            if exc.status_code != 404 or Path(path).parts[0] in ("api", "assets"):
                raise
            return await super().get_response("index.html", scope)


def mount_web(target: FastAPI, dist: Path) -> None:
    target.mount("/", SPAStaticFiles(directory=dist, html=True), name="web")


# The frontend build is mounted last: /api/* always wins over static files.
WEB_DIST = Path(__file__).resolve().parent.parent / "web" / "dist"
if WEB_DIST.is_dir():
    mount_web(app, WEB_DIST)
