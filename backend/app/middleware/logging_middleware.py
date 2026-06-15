"""
Structured Logging Middleware
==============================
Logs every HTTP request and response using structlog.
Captures: method, path, status code, duration, client IP, user agent.

Architecture:
  Request In → LoggingMiddleware → Route Handler → LoggingMiddleware → Response Out
"""
import time
import uuid
from typing import Callable
import structlog
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

logger = structlog.get_logger(__name__)


class LoggingMiddleware(BaseHTTPMiddleware):
    """
    ASGI middleware that logs every request/response pair with a unique
    request ID for distributed tracing.
    """

    # Paths excluded from verbose request logging
    EXCLUDED_PATHS = {"/health", "/metrics", "/favicon.ico"}

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Generate a unique request ID for tracing
        request_id = str(uuid.uuid4())
        request.state.request_id = request_id

        start_time = time.perf_counter()

        # Extract useful metadata
        client_ip = self._get_client_ip(request)
        path = request.url.path
        method = request.method

        # Bind request context to structlog for this request
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(
            request_id=request_id,
            method=method,
            path=path,
            client_ip=client_ip,
        )

        # Log incoming request (skip noisy health/metrics paths)
        if path not in self.EXCLUDED_PATHS:
            logger.info(
                "Request started",
                user_agent=request.headers.get("user-agent", "unknown"),
                query_params=str(request.query_params) if request.query_params else None,
            )

        # Process the request
        try:
            response = await call_next(request)
        except Exception as exc:
            duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
            logger.error(
                "Request failed with unhandled exception",
                duration_ms=duration_ms,
                error=str(exc),
            )
            raise

        # Calculate duration
        duration_ms = round((time.perf_counter() - start_time) * 1000, 2)

        # Attach request ID to response headers for client-side tracing
        response.headers["X-Request-ID"] = request_id

        # Log completed request
        if path not in self.EXCLUDED_PATHS:
            log_fn = logger.warning if response.status_code >= 400 else logger.info
            log_fn(
                "Request completed",
                status_code=response.status_code,
                duration_ms=duration_ms,
            )

        return response

    @staticmethod
    def _get_client_ip(request: Request) -> str:
        """Extract real client IP, respecting common proxy headers."""
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
        real_ip = request.headers.get("X-Real-IP")
        if real_ip:
            return real_ip
        if request.client:
            return request.client.host
        return "unknown"
