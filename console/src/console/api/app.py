"""HTTP application serving the ResumeRanker frontend."""

from __future__ import annotations

from pathlib import Path
from threading import BoundedSemaphore

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from starlette.middleware.body_limit import RequestBodyLimitMiddleware

from console.api.routes import router
from console.security.limits import RateLimiter
from console.security.request_limits import (
    MAX_REQUEST_BODY_BYTES,
    configure_multipart_memory,
)

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


def create_app() -> FastAPI:
    """Create the Console HTTP application."""

    load_dotenv()

    app = FastAPI(
        title="ResumeRanker Console",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )

    configure_multipart_memory()
    app.add_middleware(
        RequestBodyLimitMiddleware,
        max_body_size=MAX_REQUEST_BODY_BYTES,
    )

    app.state.rate_limiter = RateLimiter()
    app.state.analysis_slots = BoundedSemaphore(value=1)

    @app.middleware("http")
    async def disable_caching(request: Request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["Pragma"] = "no-cache"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(router)

    app.mount(
        "/",
        StaticFiles(directory=FRONTEND_DIR, html=True),
        name="frontend",
    )

    return app


app = create_app()
