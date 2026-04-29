"""
Security headers + logging middleware.
"""

import logging
import time
import uuid

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

import config

logger = logging.getLogger("insureai")


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Add security headers to every response."""

    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)

        # Prevent MIME-type sniffing
        response.headers["X-Content-Type-Options"] = "nosniff"
        # Prevent clickjacking
        response.headers["X-Frame-Options"] = "DENY"
        # Referrer policy
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        # Permissions policy - disable features we don't need
        response.headers["Permissions-Policy"] = "camera=(), microphone=(self), geolocation=()"
        # XSS protection (legacy but harmless)
        response.headers["X-XSS-Protection"] = "1; mode=block"

        # HSTS in production only (over HTTPS)
        if config.IS_PROD:
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"

        # CSP - API responses are JSON, but set anyway
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; "
            "frame-ancestors 'none'; "
            "base-uri 'none'"
        )

        return response


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Structured logging with request ID correlation and timing."""

    async def dispatch(self, request: Request, call_next) -> Response:
        request_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
        start = time.time()

        # Redact sensitive paths from logs
        path = request.url.path
        method = request.method

        # Stash request_id for downstream handlers
        request.state.request_id = request_id

        try:
            response = await call_next(request)
            elapsed_ms = int((time.time() - start) * 1000)

            # Don't log auth bodies, only meta
            logger.info(
                "request",
                extra={
                    "request_id": request_id,
                    "method": method,
                    "path": path,
                    "status": response.status_code,
                    "duration_ms": elapsed_ms,
                },
            )
            response.headers["X-Request-ID"] = request_id
            return response
        except Exception as e:
            elapsed_ms = int((time.time() - start) * 1000)
            logger.exception(
                "request_failed",
                extra={
                    "request_id": request_id,
                    "method": method,
                    "path": path,
                    "duration_ms": elapsed_ms,
                    "error": str(e),
                },
            )
            raise
