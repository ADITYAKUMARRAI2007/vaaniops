from __future__ import annotations

import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.core.errors import AppError
from app.core.sanitize import sanitize_text, warn_if_tts_model_unset
from app.routes import audio, benchmark, caretone, documents, dubforge, empathcall, health, presets, reports, traces
from app.store.db import init_db
from app.store.seed import seed_recorded_traces


@asynccontextmanager
async def lifespan(_: FastAPI):
    warn_if_tts_model_unset()
    init_db()
    seed_recorded_traces()
    yield


app = FastAPI(
    title="VaaniOps — Indic Voice Beta-Testing Console",
    version=settings.app_version,
    lifespan=lifespan,
)


@app.middleware("http")
async def session_cookie_middleware(request: Request, call_next):
    sid = request.cookies.get("vaaniops_sid")
    is_new = False
    if not sid or len(sid) > 64:
        sid = f"sid_{uuid.uuid4().hex[:16]}"
        is_new = True
    request.state.session_id = sid
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    if is_new:
        response.set_cookie(
            key="vaaniops_sid",
            value=sid,
            httponly=True,
            samesite="lax",
            max_age=86400 * 7,
        )
    return response


@app.exception_handler(AppError)
async def handle_app_error(_: Request, exc: AppError):
    return JSONResponse(status_code=exc.status_code, content=exc.to_payload())


@app.exception_handler(Exception)
async def handle_unexpected_error(_: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={
            "error_code": "INTERNAL",
            "message": sanitize_text(f"Unexpected server error: {type(exc).__name__}"),
            "request_id": None,
            "retryable": False,
        },
    )


app.include_router(health.router)
app.include_router(presets.router)
app.include_router(documents.router)
app.include_router(empathcall.router)
app.include_router(dubforge.router)
app.include_router(caretone.router)
app.include_router(audio.router)
app.include_router(traces.router)
app.include_router(reports.router)
app.include_router(benchmark.router)

# Serve built React/Vite frontend from frontend/dist when present
if settings.frontend_dist_dir.exists():
    assets_dir = settings.frontend_dist_dir / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/")
    def serve_index():
        return FileResponse(settings.frontend_dist_dir / "index.html")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith("api/") or full_path == "health":
            return JSONResponse(
                status_code=404,
                content={
                    "error_code": "NOT_FOUND",
                    "message": "Endpoint not found.",
                    "request_id": None,
                    "retryable": False,
                },
            )
        dist_root = settings.frontend_dist_dir.resolve()
        candidate = (dist_root / full_path).resolve()
        if candidate.is_relative_to(dist_root) and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(settings.frontend_dist_dir / "index.html")
