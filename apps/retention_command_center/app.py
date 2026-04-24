"""Retention Command Center — FastAPI entry point.

Mounts the React build as static assets and exposes the /api routes.
"""

from __future__ import annotations

import os

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from server.routes import actions, merchants, overview

app = FastAPI(
    title="Retention Command Center",
    description="Attrition risk review + retention actions for the NCR Voyix payments demo.",
    version="0.1.0",
)

app.include_router(overview.router, prefix="/api")
app.include_router(merchants.router, prefix="/api")
app.include_router(actions.router, prefix="/api")


@app.get("/api/healthz")
def healthz() -> dict:
    return {"status": "ok"}


# Serve the React build. Vite outputs to frontend/dist.
_frontend_dir = os.path.join(os.path.dirname(__file__), "frontend", "dist")
if os.path.isdir(_frontend_dir):
    _assets_dir = os.path.join(_frontend_dir, "assets")
    if os.path.isdir(_assets_dir):
        app.mount("/assets", StaticFiles(directory=_assets_dir), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        # Route unknown paths to the SPA's index.html — React Router takes over.
        return FileResponse(os.path.join(_frontend_dir, "index.html"))
