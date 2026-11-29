"""FastAPI application entrypoint."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api import admin, bookings, chat, internal, payments as payment_api, public, whatsapp as whatsapp_api
from app.config import settings
from app.db import check_db, close_pool, open_pool
from app.errors import DomainError, HoldExpiredError, NotFoundError, SeatUnavailableError, ValidationError
from app.schemas import HealthResponse

logging.basicConfig(
    level=logging.INFO,
    format='{"level":"%(levelname)s","msg":"%(message)s","logger":"%(name)s"}',
)
logger = logging.getLogger("safar_express")


@asynccontextmanager
async def lifespan(app: FastAPI):
    open_pool()
    Path(settings.RECEIPTS_DIR).mkdir(parents=True, exist_ok=True)

    # Compile LangGraph agent + Postgres checkpointer (best-effort at startup)
    try:
        from app.agent.runner import init_agent

        init_agent()
        logger.info("Agent graph initialised")
    except Exception:
        logger.exception("Agent init deferred — chat will fail until LLM/checkpointer is ready")

    try:
        yield
    finally:
        try:
            from app.agent.runner import close_agent

            close_agent()
        finally:
            close_pool()


app = FastAPI(
    title="Safar Express API",
    description="Personal AI booking agent for a single Pakistan bus company (Phase 1)",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(DomainError)
async def domain_error_handler(_request: Request, exc: DomainError):
    status = 400
    if isinstance(exc, NotFoundError):
        status = 404
    elif isinstance(exc, SeatUnavailableError):
        status = 409
    elif isinstance(exc, HoldExpiredError):
        status = 410
    elif isinstance(exc, ValidationError):
        status = 422
    return JSONResponse(
        status_code=status,
        content={"error": exc.code, "message": exc.message},
    )


@app.get("/health", response_model=HealthResponse)
def health():
    ok = check_db()
    return HealthResponse(status="ok" if ok else "degraded", database="up" if ok else "down")


app.include_router(public.router)
app.include_router(bookings.router)
app.include_router(payment_api.router)
app.include_router(admin.router)
app.include_router(chat.router)
app.include_router(internal.router)
app.include_router(whatsapp_api.router)

receipts_dir = Path(settings.RECEIPTS_DIR)
receipts_dir.mkdir(parents=True, exist_ok=True)
app.mount("/receipts", StaticFiles(directory=str(receipts_dir)), name="receipts")

# Keep placeholder so empty dir is tracked
(Path(settings.RECEIPTS_DIR) / ".gitkeep").touch(exist_ok=True)
