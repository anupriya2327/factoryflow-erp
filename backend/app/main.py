"""FactoryFlow API (FastAPI). Also serves the built React app from frontend/dist."""
from __future__ import annotations

import os

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import inspect

from . import database
from .api import auth, insights, masters, operations, sales
from .services.common import BusinessError

app = FastAPI(title="FactoryFlow API", version="1.0.0",
              description="Integrated Order-to-Audit Management System for small food manufacturers.")
app.add_middleware(CORSMiddleware, allow_origins=os.environ.get("CORS_ORIGINS", "http://localhost:5173").split(","),
                   allow_methods=["*"], allow_headers=["*"])

for r in (auth.router, masters.router, operations.router, sales.router, insights.router):
    app.include_router(r)


@app.exception_handler(BusinessError)
def business_error(_: Request, exc: BusinessError):
    return JSONResponse(status_code=exc.status, content={"detail": exc.message, "data": _plain(exc.detail)})


def _plain(o):
    from fastapi.encoders import jsonable_encoder
    return jsonable_encoder(o)


@app.on_event("startup")
def ensure_db():
    """First start: create and seed the database so `uvicorn` alone gives a working demo."""
    if not inspect(database.engine).has_table("users"):
        from .cli import rebuild
        rebuild(with_history=True, run_benchmark=False)


@app.get("/api/health")
def health():
    return {"status": "ok", "database": database.engine.url.get_backend_name()}


DIST = os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "dist")
if os.path.isdir(DIST):
    app.mount("/assets", StaticFiles(directory=os.path.join(DIST, "assets")), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        f = os.path.join(DIST, path)
        if path and os.path.isfile(f):
            return FileResponse(f)
        return FileResponse(os.path.join(DIST, "index.html"))
