"""What can go wrong, in the app's own words, and the one place that turns it into an HTTP reply."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from redis.exceptions import RedisError
from sqlalchemy.exc import OperationalError
from starlette.exceptions import HTTPException

from app.core.logging import request_id

log = logging.getLogger(__name__)


class AppError(Exception):
    """The message is written for the reader and safe to show."""

    code = "error"


class InvalidInputError(AppError):
    code = "invalid_input"


class NotSignedInError(AppError):
    code = "not_signed_in"


class NotAllowedError(AppError):
    code = "not_allowed"


class NotFoundError(AppError):
    code = "not_found"


class ConflictError(AppError):
    code = "conflict"


class TooManyRequestsError(AppError):
    code = "too_many_requests"


class UpstreamError(AppError):
    """Another service, such as the model, gave no usable answer."""

    code = "upstream_failed"


class BookError(AppError):
    """The uploaded file cannot be turned into readable text."""

    code = "unreadable_book"


STATUS: dict[type[AppError], int] = {
    InvalidInputError: 422,
    NotSignedInError: 401,
    NotAllowedError: 403,
    NotFoundError: 404,
    ConflictError: 409,
    TooManyRequestsError: 429,
    UpstreamError: 502,
    BookError: 422,
}


def error_reply(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse({"code": code, "message": message, "request_id": request_id.get()}, status)


def app_error(_: Request, exc: Exception) -> JSONResponse:
    status = next((STATUS[kind] for kind in type(exc).__mro__ if kind in STATUS), 500)
    return error_reply(status, getattr(exc, "code", "error"), str(exc))


def invalid_request(_: Request, exc: Exception) -> JSONResponse:
    problems = exc.errors() if isinstance(exc, RequestValidationError) else []
    message = (
        "; ".join(f"{'.'.join(map(str, p['loc'][1:]))}: {p['msg']}" for p in problems) or "The request is not valid."
    )
    return error_reply(422, "invalid_request", message)


def http_error(_: Request, exc: Exception) -> JSONResponse:
    status = exc.status_code if isinstance(exc, HTTPException) else 500
    return error_reply(status, "http_error", str(getattr(exc, "detail", "")))


def service_down(_: Request, exc: Exception) -> JSONResponse:
    log.error("A database does not answer", exc_info=exc)
    return error_reply(503, "service_unavailable", "bookSum cannot reach its database. Please try again in a moment.")


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, app_error)
    app.add_exception_handler(RequestValidationError, invalid_request)
    app.add_exception_handler(HTTPException, http_error)
    app.add_exception_handler(OperationalError, service_down)
    app.add_exception_handler(RedisError, service_down)
