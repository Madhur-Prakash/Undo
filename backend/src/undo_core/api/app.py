"""FastAPI application factory. Bound to loopback by the daemon; every route except /ping needs the token.

The OpenAPI schema and the interactive docs need the token too: as a header, or, because a
browser cannot send one when opening a page, as ``?token=`` on the docs URL. That URL answers
with a cookie holding a random docs-only session id (never the token; HttpOnly, SameSite=Strict,
path ``/api/v1/docs``) and a redirect to ``/docs`` without the token, so the token does not
stay in the address bar or the history, and other servers on 127.0.0.1 never receive it.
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
DOCS_PATH = f"{PREFIX}/docs"
_MAX_DOCS_SESSIONS = 20  # docs sessions kept in memory; the oldest is forgotten first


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
    docs_sessions: list[str] = []  # docs-only session ids; forgotten when the daemon stops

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

    def _header_or_query_token(request: Request) -> str:
        """The API token from the Authorization / X-Undo-Token header or ``?token=``."""
        header = request.headers.get("Authorization", "")
        if header.lower().startswith("bearer "):
            return header[7:].strip()
        return request.headers.get("X-Undo-Token", "") or request.query_params.get("token", "")

    def _check_token(supplied: str) -> bool:
        expected: str = app.state.token
        return bool(supplied) and secrets.compare_digest(supplied.encode(), expected.encode())

    def _docs_session(request: Request) -> bool:
        """True if the request carries a docs session cookie this daemon handed out."""
        sid = request.cookies.get(DOCS_COOKIE, "")
        return bool(sid) and any(
            secrets.compare_digest(sid.encode(), known.encode()) for known in docs_sessions
        )

    def _require_docs_access(request: Request) -> None:
        if not (_check_token(_header_or_query_token(request)) or _docs_session(request)):
            raise AuthenticationError(
                "Missing or invalid API token (open the docs as /api/v1/docs?token=<token>)"
            )

    @app.get(f"{PREFIX}/openapi.json", include_in_schema=False)
    def openapi_schema(request: Request) -> dict[str, Any]:
        """For tools: the token in a header or ``?token=`` (no cookie here)."""
        if not _check_token(_header_or_query_token(request)):
            raise AuthenticationError("Missing or invalid API token")
        return app.openapi()

    @app.get(f"{DOCS_PATH}/openapi.json", include_in_schema=False)
    def docs_openapi_schema(request: Request) -> dict[str, Any]:
        """The schema the docs page loads, with its session cookie."""
        _require_docs_access(request)
        return app.openapi()

    @app.get(DOCS_PATH, include_in_schema=False)
    def docs_page(request: Request) -> Response:
        if "token" in request.query_params:
            if not _check_token(request.query_params["token"]):
                raise AuthenticationError("Invalid API token")
            # Swap the token in the URL for a random docs-only session id, then show the page
            # without the token. The cookie never holds the token: browsers send cookies to
            # every port of 127.0.0.1, so another local server could otherwise receive it.
            sid = secrets.token_urlsafe(32)
            docs_sessions.append(sid)
            del docs_sessions[:-_MAX_DOCS_SESSIONS]
            redirect = RedirectResponse(DOCS_PATH, status_code=303)
            redirect.set_cookie(DOCS_COOKIE, sid, httponly=True, samesite="strict", path=DOCS_PATH)
            return redirect
        _require_docs_access(request)
        page: HTMLResponse = get_swagger_ui_html(
            openapi_url=f"{DOCS_PATH}/openapi.json", title="Undo local API"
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
