"""Revenue Forecast Explorer — FastAPI entry point."""

from __future__ import annotations

import os

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from server.routes import movers, overview

app = FastAPI(
    title="Revenue Forecast Explorer",
    description="Portfolio revenue forecasting + scenario exploration for the NCR Voyix payments demo.",
    version="0.1.0",
)

app.include_router(overview.router, prefix="/api")
app.include_router(movers.router, prefix="/api")


@app.get("/api/healthz")
def healthz() -> dict:
    return {"status": "ok"}


_frontend_dir = os.path.join(os.path.dirname(__file__), "frontend", "dist")
if os.path.isdir(_frontend_dir):
    _assets_dir = os.path.join(_frontend_dir, "assets")
    if os.path.isdir(_assets_dir):
        app.mount("/assets", StaticFiles(directory=_assets_dir), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        return FileResponse(os.path.join(_frontend_dir, "index.html"))
