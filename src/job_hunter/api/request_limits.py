"""ASGI request body limit applied before any route parses the body."""

from __future__ import annotations

from collections.abc import Mapping

from fastapi import HTTPException, status
from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

BODY_TOO_LARGE_DETAIL = "request body exceeds the size limit"


class RequestBodyLimitMiddleware:
    """Reject bodies above a byte limit by declared length or while streaming.

    A declared ``Content-Length`` above the limit is refused without reading
    the body. Bodies without a declared length, including chunked bodies, are
    counted as they arrive and the read is interrupted by an HTTP 413 as soon as
    the limit is crossed, so routes never receive or parse the excess.
    ``path_limits`` gives an exact path its own limit; every other path uses
    ``max_body_bytes``.
    """

    def __init__(
        self,
        app: ASGIApp,
        *,
        max_body_bytes: int,
        path_limits: Mapping[str, int] | None = None,
    ) -> None:
        limits = dict(path_limits or {})
        if max_body_bytes < 1 or any(limit < 1 for limit in limits.values()):
            raise ValueError("body limits must be positive")
        self._app = app
        self._max_body_bytes = max_body_bytes
        self._path_limits = limits

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        limit = self._path_limits.get(scope["path"], self._max_body_bytes)
        declared = Headers(scope=scope).get("content-length")
        if declared is not None:
            if not declared.isdigit():
                await JSONResponse(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    content={"detail": "invalid content length"},
                )(scope, receive, send)
                return
            if int(declared) > limit:
                await JSONResponse(
                    status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                    content={"detail": BODY_TOO_LARGE_DETAIL},
                )(scope, receive, send)
                return

        received = 0

        async def limited_receive() -> Message:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > limit:
                    raise HTTPException(
                        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                        detail=BODY_TOO_LARGE_DETAIL,
                    )
            return message

        await self._app(scope, limited_receive, send)
