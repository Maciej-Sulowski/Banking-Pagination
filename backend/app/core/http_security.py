"""Security headers for every response, and CORS for explicitly allowed origins."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import API_V1_PREFIX, Settings

SECURITY_HEADERS = {
    # Stops browsers from guessing a content type, such as running JSON as a script.
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Resource-Policy": "same-origin",
}

# The API returns data only, so a browser must never load or embed anything from a response.
API_CONTENT_SECURITY_POLICY = "default-src 'none'; frame-ancestors 'none'"


class SecurityHeadersMiddleware:
    def __init__(self, app: ASGIApp, *, hsts: bool) -> None:
        self._app = app
        self._hsts = hsts

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                for name, value in SECURITY_HEADERS.items():
                    headers.setdefault(name, value)
                if self._hsts:
                    headers.setdefault("Strict-Transport-Security", "max-age=31536000")
                # Not for the Swagger UI and ReDoc pages, which load scripts.
                if scope["path"].startswith(API_V1_PREFIX):
                    headers.setdefault("Content-Security-Policy", API_CONTENT_SECURITY_POLICY)
                    # Financial data must not stay in the browser's cache after signing out.
                    headers.setdefault("Cache-Control", "no-store")
            await send(message)

        await self._app(scope, receive, send_with_headers)


def add_http_security(app: FastAPI, settings: Settings) -> None:
    if settings.cors_allowed_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_allowed_origins,
            # Needed for the refresh token cookie.
            allow_credentials=True,
            allow_methods=["GET", "POST"],
            allow_headers=["Authorization", "Content-Type"],
            expose_headers=["Retry-After"],
        )
    # Added last, so that it also covers the answers to CORS preflight requests.
    app.add_middleware(SecurityHeadersMiddleware, hsts=settings.environment == "production")
