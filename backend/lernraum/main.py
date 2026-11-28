"""Application factory.

Run with: uvicorn lernraum.main:create_app --factory
"""

from __future__ import annotations

import ipaddress
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from lernraum import __version__, jobs
from lernraum import processing as _processing  # noqa: F401 - registers the job handlers
from lernraum.api import (
    flashcards,
    materials,
    mock_exams,
    quizzes,
    specs,
    subjects,
    system,
    topics,
)
from lernraum.api import settings as settings_api
from lernraum.config import Settings
from lernraum.db import migrate
from lernraum.llm.base import LlmError
from lernraum.seed import seed_demo


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    trusted = settings.trusted_proxy_networks  # fails at startup on a malformed entry

    settings.data_dir.mkdir(parents=True, exist_ok=True)
    migrate(settings.db_path, settings.data_dir)
    if settings.seed_demo:
        seed_demo(settings.db_path, settings.data_dir)
    jobs.requeue_interrupted(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        worker = None
        if settings.run_worker:
            worker = jobs.Worker(settings)
            worker.start()
        app.state.worker = worker
        yield
        if worker is not None:
            worker.stop()

    app = FastAPI(
        title="Lernraum",
        version=__version__,
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.worker = None

    if trusted:

        @app.middleware("http")
        async def only_through_proxy(
            request: Request, call_next: Callable[[Request], Awaitable[Response]]
        ) -> Response:
            if request.url.path != "/api/health" and not _comes_from(request, trusted):
                return JSONResponse(
                    status_code=403, content={"detail": "Requests must come through the reverse proxy"}
                )
            return await call_next(request)

    @app.exception_handler(LlmError)
    async def llm_failed(_: Request, error: LlmError) -> JSONResponse:
        return JSONResponse(status_code=502, content={"detail": f"Model request failed: {error}"})

    api = APIRouter(prefix="/api")
    for module in (system, subjects, materials, specs, topics, quizzes, flashcards, mock_exams, settings_api):
        api.include_router(module.router)
    api.include_router(subjects.exams_router)
    app.include_router(api)

    _mount_frontend(app, settings)
    return app


def _comes_from(
    request: Request, networks: tuple[ipaddress.IPv4Network | ipaddress.IPv6Network, ...]
) -> bool:
    host = request.client.host if request.client else ""
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return False
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
        address = address.ipv4_mapped
    return any(address in network for network in networks)


def _mount_frontend(app: FastAPI, settings: Settings) -> None:
    """Serve the built single-page app. Unknown paths fall back to index.html."""
    static_dir = settings.static_dir
    if static_dir is None or not (static_dir / "index.html").is_file():
        return
    root = static_dir.resolve()
    if (root / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=root / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def frontend(full_path: str) -> FileResponse:
        if full_path == "api" or full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not found")
        candidate = (root / full_path).resolve()
        if full_path and candidate.is_file() and root in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(root / "index.html")
