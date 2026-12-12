"""FastAPI application factory. Bound to loopback by the daemon; every route except /ping needs the token.

The OpenAPI schema and the interactive docs need the token too: as a header, or, because a
browser cannot send one when opening a page, as ``?token=`` on the docs URL. That URL answers
with a session cookie (HttpOnly, SameSite=Strict, only for these two pages) and a redirect to
``/docs`` without the token, so the token does not stay in the address bar or the history.
"""

from __future__ import annotations

import ipaddress
import secrets
from collections.abc import Callable
from typing import Any

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response

from undo_core import API_VERSION, __version__
from undo_core.api.dependencies import require_token
from undo_core.api.routes import (
    files,
    health,
    history,
    restore,
    roots,
    settings,
    snapshots,
    storage,
)
from undo_core.service import UndoService
from undo_core.utils.errors import AuthenticationError, UndoError
from undo_core.utils.logging import get_logger

log = get_logger(__name__)
PREFIX = f"/api/{API_VERSION}"
DOCS_COOKIE = "undo_docs"


def create_app(
    service: UndoService, *, token: str, on_shutdown: Callable[[], None] | None = None
) -> FastAPI:
    app = FastAPI(
        title="Undo local API",
        version=__version__,
        description="Local, token-protected API of the Undo daemon.",
        openapi_url=None,  # served below, behind the token
        docs_url=None,
        redoc_url=None,
    )
    app.state.service = service
    app.state.token = token
    app.state.on_shutdown = on_shutdown or (lambda: None)

    @app.exception_handler(UndoError)
    async def _undo_error(_request: Request, exc: UndoError) -> JSONResponse:
        return JSONResponse(status_code=exc.status, content={"error": exc.to_dict()})

    @app.exception_handler(RequestValidationError)
    async def _validation(_request: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "invalid_input",
                    "message": "Invalid request",
                    "details": {"errors": exc.errors()},
                }
            },
        )

    @app.exception_handler(Exception)
    async def _unexpected(request: Request, exc: Exception) -> JSONResponse:
        log.exception("unhandled API error")
        # The exception text can name internal paths; only clients on this computer see it.
        message = (
            f"{type(exc).__name__}: {exc}"
            if _is_loopback(request)
            else "Unexpected error in the Undo daemon (see its log: undo logs)"
        )
        return JSONResponse(
            status_code=500,
            content={"error": {"code": "internal_error", "message": message, "details": {}}},
        )

    @app.get(f"{PREFIX}/ping", tags=["health"])
    def ping() -> dict[str, str]:
        """Unauthenticated liveness probe used for discovery (no version, no data)."""
        return {"app": "undo"}

    def _docs_token(request: Request) -> str:
        """The token from the Authorization / X-Undo-Token header, ``?token=`` or the cookie."""
        header = request.headers.get("Authorization", "")
        supplied = (
            header[7:].strip()
            if header.lower().startswith("bearer ")
            else request.headers.get("X-Undo-Token", "")
            or request.query_params.get("token", "")
            or request.cookies.get(DOCS_COOKIE, "")
        )
        expected: str = request.app.state.token
        if not supplied or not secrets.compare_digest(supplied.encode(), expected.encode()):
            raise AuthenticationError(
                "Missing or invalid API token (open the docs as /api/v1/docs?token=<token>)"
            )
        return supplied

    @app.get(f"{PREFIX}/openapi.json", include_in_schema=False)
    def openapi_schema(request: Request) -> dict[str, Any]:
        _docs_token(request)
        return app.openapi()

    @app.get(f"{PREFIX}/docs", include_in_schema=False)
    def docs_page(request: Request) -> Response:
        token = _docs_token(request)
        if "token" in request.query_params:
            # Swap the token in the URL for a cookie, then show the page without it.
            redirect = RedirectResponse(f"{PREFIX}/docs", status_code=303)
            redirect.set_cookie(DOCS_COOKIE, token, httponly=True, samesite="strict", path=PREFIX)
            return redirect
        page: HTMLResponse = get_swagger_ui_html(
            openapi_url=f"{PREFIX}/openapi.json", title="Undo local API"
        )
        page.headers["Cache-Control"] = "no-store"
        return page

    auth = [Depends(require_token)]
    for module in (health, roots, files, history, restore, snapshots, storage, settings):
        app.include_router(module.router, prefix=PREFIX, dependencies=auth)
    return app


def _is_loopback(request: Request) -> bool:
    host = request.client.host if request.client else ""
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return host in ("localhost", "testclient")
