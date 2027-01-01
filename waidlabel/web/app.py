from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm.exc import StaleDataError

from .. import __version__
from ..config import get_settings
from .security import SecurityMiddleware
from . import (
    routes_auth, routes_assets, routes_backup, routes_history, routes_master, routes_settings, routes_stock, routes_templates,
)


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="WaidLabel", version=__version__, docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(SecurityMiddleware)

    for module in (
        routes_auth, routes_master, routes_templates, routes_history, routes_settings, routes_assets, routes_stock, routes_backup,
    ):
        app.include_router(module.router)

    @app.exception_handler(StaleDataError)
    def stale(_request, _error):
        return JSONResponse({"detail": "Gerade hat jemand anderes dort gebucht. Bitte noch einmal versuchen."}, status_code=409)

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    dist: Path = settings.dist_dir
    index = dist / "index.html"
    if (dist / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        # Unbekannte API-Pfade nicht mit der SPA beantworten
        if path.startswith("api/"):
            raise HTTPException(404)
        candidate = (dist / path).resolve()
        if path and candidate.is_file() and dist.resolve() in candidate.parents:
            return FileResponse(candidate)
        if index.is_file():
            # index.html nie cachen, damit Updates sofort ankommen (Assets sind gehasht)
            return FileResponse(index, headers={"Cache-Control": "no-cache"})
        return JSONResponse(
            {"detail": "Frontend nicht gebaut (frontend/: npm ci && npm run build)"}, status_code=503
        )

    return app


app = create_app()
