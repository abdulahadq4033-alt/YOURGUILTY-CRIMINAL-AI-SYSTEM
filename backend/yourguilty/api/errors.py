"""RFC 7807 Problem Details models and uniform FastAPI exception handlers."""

from __future__ import annotations

from http import HTTPStatus
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

PROBLEM_JSON_MEDIA_TYPE = "application/problem+json"
_UNIFORM_NOT_FOUND_TITLE = "Not Found"
_UNIFORM_NOT_FOUND_DETAIL = "Resource not found."


class ProblemDetail(BaseModel):
    """RFC 7807 Problem Details payload."""

    type: str = "about:blank"
    title: str
    status: int
    detail: str
    instance: str | None = None


class ProblemException(Exception):
    """Base application exception rendered as RFC 7807 problem+json."""

    def __init__(
        self,
        status_code: int,
        title: str,
        detail: str,
        error_type: str = "about:blank",
    ) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.title = title
        self.detail = detail
        self.error_type = error_type


class ResourceNotFoundError(ProblemException):
    """Raised when a requested resource does not exist."""

    def __init__(self) -> None:
        super().__init__(
            status_code=404,
            title=_UNIFORM_NOT_FOUND_TITLE,
            detail=_UNIFORM_NOT_FOUND_DETAIL,
        )


class UnauthorizedAccessError(ProblemException):
    """Raised when access is denied; intentionally identical to 404 (INV-11)."""

    def __init__(self) -> None:
        super().__init__(
            status_code=404,
            title=_UNIFORM_NOT_FOUND_TITLE,
            detail=_UNIFORM_NOT_FOUND_DETAIL,
        )


def _problem_response(
    request: Request,
    *,
    status_code: int,
    title: str,
    detail: str,
    error_type: str = "about:blank",
    extra: dict[str, Any] | None = None,
) -> JSONResponse:
    """Build an application/problem+json response."""
    payload = ProblemDetail(
        type=error_type,
        title=title,
        status=status_code,
        detail=detail,
        instance=str(request.url.path),
    ).model_dump()
    if extra:
        payload.update(extra)
    return JSONResponse(
        status_code=status_code,
        content=payload,
        media_type=PROBLEM_JSON_MEDIA_TYPE,
    )


def _status_title(status_code: int) -> str:
    """Resolve standard HTTP reason phrase for a status code."""
    try:
        return HTTPStatus(status_code).phrase
    except ValueError:
        return "Error"


def register_exception_handlers(app: FastAPI) -> None:
    """Register RFC 7807 exception handlers on a FastAPI application."""

    @app.exception_handler(ProblemException)
    async def handle_problem_exception(
        request: Request,
        exc: ProblemException,
    ) -> JSONResponse:
        return _problem_response(
            request,
            status_code=exc.status_code,
            title=exc.title,
            detail=exc.detail,
            error_type=exc.error_type,
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(
        request: Request,
        exc: StarletteHTTPException,
    ) -> JSONResponse:
        # INV-11: Unauthorized (403) and missing (404) share one uniform 404 response.
        if exc.status_code in (403, 404):
            return _problem_response(
                request,
                status_code=404,
                title=_UNIFORM_NOT_FOUND_TITLE,
                detail=_UNIFORM_NOT_FOUND_DETAIL,
            )
        detail = exc.detail if isinstance(exc.detail, str) else _status_title(exc.status_code)
        return _problem_response(
            request,
            status_code=exc.status_code,
            title=_status_title(exc.status_code),
            detail=detail,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        sanitized_errors = [
            {
                "loc": list(err.get("loc", ())),
                "msg": err.get("msg", ""),
                "type": err.get("type", ""),
            }
            for err in exc.errors()
        ]
        return _problem_response(
            request,
            status_code=422,
            title="Unprocessable Entity",
            detail="Request validation failed.",
            extra={"errors": sanitized_errors},
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_exception(
        request: Request,
        _exc: Exception,
    ) -> JSONResponse:
        return _problem_response(
            request,
            status_code=500,
            title="Internal Server Error",
            detail="An unexpected error occurred.",
        )
