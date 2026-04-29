"""
Insurance Agent MVP - FastAPI entry point with production-grade security.
"""

import logging
import sys
from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from dotenv import load_dotenv

# Ensure backend dir is on path for imports
sys.path.insert(0, str(Path(__file__).parent))

load_dotenv()

import config
config.validate_config()

from models.database import init_db, cleanup_expired_tokens
from api.routes_auth import router as auth_router
from api.routes_policy import router as policy_router
from api.routes_claims import router as claims_router
from api.routes_adjuster import router as adjuster_router
from api.security_middleware import SecurityHeadersMiddleware, RequestLoggingMiddleware
from api.rate_limit import limiter

from slowapi.errors import RateLimitExceeded
from slowapi import _rate_limit_exceeded_handler


# Structured logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
)
logger = logging.getLogger("insureai")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    cleanup_expired_tokens()
    logger.info(f"Insurance Agent MVP starting (env={config.ENV})")
    yield
    logger.info("Insurance Agent MVP shutting down")


app = FastAPI(
    title="Insurance Agent MVP",
    description="AI-powered insurance assistant with policy Q&A, claims processing, and human-in-the-loop adjuster review.",
    version="1.0.0",
    lifespan=lifespan,
    # Disable docs in production
    docs_url=None if config.IS_PROD else "/docs",
    redoc_url=None if config.IS_PROD else "/redoc",
    openapi_url=None if config.IS_PROD else "/openapi.json",
)

# Rate limiter
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# Middleware (order matters - outer applied last)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RequestLoggingMiddleware)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=True,  # Required for cookies
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-Request-ID"],
    expose_headers=["X-Request-ID"],
)

# Generic error handler - never leak stack traces in production
@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    request_id = getattr(request.state, "request_id", "unknown")
    logger.exception(f"Unhandled exception (request_id={request_id}): {exc}")
    if config.IS_PROD:
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error", "request_id": request_id},
        )
    return JSONResponse(
        status_code=500,
        content={"detail": str(exc), "request_id": request_id},
    )


# Routes
app.include_router(auth_router)
app.include_router(policy_router)
app.include_router(claims_router)
app.include_router(adjuster_router)


@app.get("/")
async def root():
    return {"name": "Insurance Agent MVP", "version": "1.0.0", "status": "running"}


@app.get("/health")
async def health():
    return {"status": "ok"}
