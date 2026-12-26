"""Around every request: a request ID, a size limit, safe headers, one log line and one metric."""

import logging
import re
import time
from uuid import uuid4

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.exceptions import error_reply
from app.core.logging import request_id
from app.core.observability import REQUESTS

log = logging.getLogger(__name__)
MAX_BODY_BYTES = 26 * 1024 * 1024  # one book of 25 MB and its form fields
CONTENT_POLICY = "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'"
DOCS_POLICY = (
    "default-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; img-src 'self' data: https://fastapi.tiangolo.com"
)


class RequestMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers, path, started, status = Headers(scope=scope), scope["path"], time.monotonic(), 500
        given = headers.get("x-request-id", "")
        request_id.set(given if re.fullmatch(r"[\w-]{8,64}", given) else uuid4().hex)

        async def reply(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                out = MutableHeaders(scope=message)
                out["X-Request-ID"] = request_id.get()
                out["X-Content-Type-Options"] = "nosniff"
                out["Referrer-Policy"] = "same-origin"
                out["Content-Security-Policy"] = DOCS_POLICY if path == "/api/docs" else CONTENT_POLICY
                # pages are rechecked on every load, answers with the reader's data are never kept
                out.setdefault("Cache-Control", "no-store" if path.startswith("/api/") else "no-cache")
            await send(message)

        size = headers.get("content-length", "0")
        try:
            if "transfer-encoding" in headers or not size.isdigit() or int(size) > MAX_BODY_BYTES:
                await error_reply(422, "too_large", "That file is over 25 MB. Try a smaller edition.")(
                    scope, receive, reply
                )
            else:
                await self.app(scope, receive, reply)
        except Exception:
            log.exception("Unexpected error")
            await error_reply(500, "internal_error", "Something went wrong. Please try again.")(scope, receive, reply)
        finally:
            seconds = time.monotonic() - started
            route = getattr(scope.get("route"), "path", "other")  # the pattern, so that IDs do not fill the metrics
            REQUESTS.labels(scope["method"], route, status).observe(seconds)
            if not path.startswith("/health"):
                extra = {
                    "method": scope["method"],
                    "path": path,
                    "status": status,
                    "duration_ms": round(seconds * 1000),
                }
                log.info("request", extra={"extra": extra})
