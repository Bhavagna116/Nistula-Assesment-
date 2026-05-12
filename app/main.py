"""
main.py — FastAPI application entry point.

Responsibilities:
  - Create and configure the FastAPI app instance.
  - Register routers (webhook + analytics).
  - Add request timing middleware.
  - Expose /health endpoint.
  - Validate environment on startup.
"""

import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.models.response_models import HealthResponse
from app.routes.webhook import router as webhook_router
from app.routes.analytics import router as analytics_router
from app.utils.logger import get_logger

logger = get_logger(__name__)


def create_app() -> FastAPI:
    """Application factory — returns a configured FastAPI instance."""
    settings = get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        """Startup and shutdown lifecycle handler."""
        try:
            s = get_settings()
            get_logger(__name__).info(
                f"Starting {s.app_name} v{s.app_version} | "
                f"model={s.claude_model} | debug={s.debug}"
            )
        except Exception as exc:
            get_logger(__name__).error(f"Startup failed — check .env: {exc}")
            raise
        yield  # Application runs here

    app = FastAPI(
        title=settings.app_name,
        description=(
            "**Nistula Summer Internship 2026 — Technical Assessment**\n\n"
            "AI-powered guest messaging backend. Classifies inbound guest messages "
            "from any channel, detects language and urgency, drafts replies with Claude, "
            "scores confidence, and routes to the right action.\n\n"
            "**Extra features beyond the brief:**\n"
            "- Multilingual detection (Hindi, French, Russian, Arabic, etc.)\n"
            "- Urgency/priority scoring (P1–P4)\n"
            "- Conversation history (last 5 turns per booking_ref)\n"
            "- Analytics endpoints (`/analytics/stats`, `/analytics/conversations/{ref}`)\n"
            "- In-memory property context LRU cache\n"
            "- IP rate limiting\n\n"
            "**Visit `/docs` for interactive Swagger UI.**"
        ),
        version=settings.app_version,
        lifespan=lifespan,
        contact={
            "name": "Nistula Engineering",
            "url": "https://nistula.com",
        },
        license_info={"name": "Private"},
    )

    # ── CORS ─────────────────────────────────────────────────────────────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # tighten for production
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Request timing middleware ─────────────────────────────────────────────
    @app.middleware("http")
    async def add_request_timing(request: Request, call_next):
        start = time.time()
        response = await call_next(request)
        latency_ms = int((time.time() - start) * 1000)
        response.headers["X-Process-Time-Ms"] = str(latency_ms)
        logger.info(
            f"{request.method} {request.url.path} "
            f"→ {response.status_code} in {latency_ms}ms"
        )
        return response

    # ── Health check ──────────────────────────────────────────────────────────
    @app.get(
        "/health",
        response_model=HealthResponse,
        tags=["Health"],
        summary="Service health check",
    )
    async def health_check():
        """Returns 200 with status=healthy when the service is running."""
        return HealthResponse(version=get_settings().app_version)

    # ── Routers ───────────────────────────────────────────────────────────────
    app.include_router(webhook_router)
    app.include_router(analytics_router)

    return app


app = create_app()
