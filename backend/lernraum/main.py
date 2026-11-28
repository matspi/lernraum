"""Application factory.

Run with: uvicorn lernraum.main:create_app --factory
"""

from __future__ import annotations

from fastapi import APIRouter, FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from lernraum import __version__
from lernraum.api import settings as settings_api
from lernraum.api import subjects, system
from lernraum.config import Settings
from lernraum.db import migrate
from lernraum.seed import seed_demo


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()

    settings.data_dir.mkdir(parents=True, exist_ok=True)
    migrate(settings.db_path, settings.data_dir)
    if settings.seed_demo:
        seed_demo(settings.db_path, settings.data_dir)

    app = FastAPI(
        title="Lernraum",
        version=__version__,
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    app.state.settings = settings

    api = APIRouter(prefix="/api")
    api.include_router(system.router)
    api.include_router(subjects.router)
    api.include_router(settings_api.router)
    app.include_router(api)

    _mount_frontend(app, settings)
    return app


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
