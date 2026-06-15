"""
Global Exception Handler
=========================
Converts all exceptions into consistent JSON responses using the
standard API envelope: { success, data, message, errors }.

Handled exception types:
  - HTTPException (FastAPI / Starlette)
  - RequestValidationError (Pydantic v2 validation failures)
  - ValueError, PermissionError, FileNotFoundError (domain errors)
  - Generic Exception (500 fallback)
"""
import structlog
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = structlog.get_logger(__name__)


def _error_response(
    status_code: int,
    message: str,
    errors: list | None = None,
    request_id: str | None = None,
) -> JSONResponse:
    """Build a standardised error JSON response."""
    return JSONResponse(
        status_code=status_code,
        content={
            "success": False,
            "data": None,
            "message": message,
            "errors": errors or [],
            "request_id": request_id,
        },
    )


def register_exception_handlers(app: FastAPI) -> None:
    """
    Registers all global exception handlers on the FastAPI application.
    Call this once during app creation.
    """

    # ─────────────────────────────────────────────────────
    # FastAPI / Starlette HTTP Exceptions
    # ─────────────────────────────────────────────────────
    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        logger.warning(
            "HTTP exception",
            status_code=exc.status_code,
            detail=exc.detail,
            path=request.url.path,
            request_id=request_id,
        )
        return _error_response(
            status_code=exc.status_code,
            message=str(exc.detail),
            request_id=request_id,
        )

    # ─────────────────────────────────────────────────────
    # Pydantic v2 Validation Errors (request body / query params)
    # ─────────────────────────────────────────────────────
    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)

        # Format Pydantic v2 error list for clean client-facing output
        errors = []
        for error in exc.errors():
            field = " → ".join(str(loc) for loc in error["loc"] if loc != "body")
            errors.append({
                "field": field,
                "message": error["msg"],
                "type": error["type"],
            })

        logger.warning(
            "Validation error",
            errors=errors,
            path=request.url.path,
            request_id=request_id,
        )
        return _error_response(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            message="Validation failed. Please check your input.",
            errors=errors,
            request_id=request_id,
        )

    # ─────────────────────────────────────────────────────
    # Domain / Business Logic Errors
    # ─────────────────────────────────────────────────────
    @app.exception_handler(ValueError)
    async def value_error_handler(
        request: Request, exc: ValueError
    ) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        logger.warning(
            "Business logic error",
            error=str(exc),
            path=request.url.path,
        )
        return _error_response(
            status_code=status.HTTP_400_BAD_REQUEST,
            message=str(exc),
            request_id=request_id,
        )

    @app.exception_handler(PermissionError)
    async def permission_error_handler(
        request: Request, exc: PermissionError
    ) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        return _error_response(
            status_code=status.HTTP_403_FORBIDDEN,
            message=str(exc) or "You do not have permission to perform this action.",
            request_id=request_id,
        )

    @app.exception_handler(FileNotFoundError)
    async def not_found_error_handler(
        request: Request, exc: FileNotFoundError
    ) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        return _error_response(
            status_code=status.HTTP_404_NOT_FOUND,
            message=str(exc) or "Resource not found.",
            request_id=request_id,
        )

    # ─────────────────────────────────────────────────────
    # Catch-All 500 Handler
    # ─────────────────────────────────────────────────────
    @app.exception_handler(Exception)
    async def generic_exception_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        logger.error(
            "Unhandled exception",
            error=str(exc),
            exc_info=True,
            path=request.url.path,
            request_id=request_id,
        )
        return _error_response(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            message="An unexpected error occurred. Please try again later.",
            request_id=request_id,
        )
