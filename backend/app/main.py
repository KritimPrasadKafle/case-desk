"""Application entry point: builds the app and wires the pieces together.
No business logic lives here."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text
from prometheus_fastapi_instrumentator import Instrumentator

from app.api.errors import add_exception_handlers
from app.api.middleware import add_middleware
from app.api.router import api_router
from app.core.config import get_settings
from app.core.db import assert_role_respects_rls, engine
from app.core.logging import configure_logging

logger = logging.getLogger("casedesk")
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    settings.validate_for_runtime()
    try:
        await assert_role_respects_rls()
    except RuntimeError:
        if settings.env == "production":
            raise
        logger.warning("Database role bypasses row-level security; do not use it beyond local work")
    yield
    await engine.dispose()


app = FastAPI(
    title="Case desk API",
    version="0.1.0",
    lifespan=lifespan,
    # Interactive docs describe every endpoint; keep them off the public internet.
    openapi_url=None if settings.env == "production" else "/openapi.json",
)

add_middleware(app)
add_exception_handlers(app)
app.include_router(api_router)
# Request counts and latencies for Prometheus, served at /metrics.
Instrumentator(excluded_handlers=["/health", "/metrics"]).instrument(app).expose(
    app, include_in_schema=False
)


@app.get("/health", tags=["health"])
async def health() -> dict[str, str]:
    async with engine.connect() as conn:
        await conn.execute(text("select 1"))
    return {"status": "ok"}
