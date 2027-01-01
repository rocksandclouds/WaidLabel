"""Schutz vor jeder Route: Anmeldung, Herkunft der Anfrage, Größe, Sicherheits-Header.

Die API ist grundsätzlich gesperrt; ohne Anmeldung geht nur, was in `PUBLIC` steht. Geprüft wird hier und nicht per
Dependency, weil FastAPI den Inhalt einer Anfrage schon vor den Dependencies einliest.
"""

import json

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers, MutableHeaders
from starlette.requests import cookie_parser

from ..access import Access
from ..auth import Login, find_session
from ..config import get_settings
from ..db import get_db, session_scope

PUBLIC = {
    "/api/health",
    "/api/auth/state",
    "/api/auth/login",
    "/api/auth/passkey/options",
    "/api/auth/passkey",
    "/api/auth/link",
    "/api/auth/link/totp",
    "/api/auth/link/password",
    "/api/auth/link/passkey/options",
    "/api/auth/link/passkey",
}
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
# nur über HTTPS: der Präfix verhindert, dass eine andere Subdomain das Cookie setzt
COOKIE_SECURE, COOKIE_PLAIN = "__Host-waidlabel", "waidlabel"

MB = 1024 * 1024
MAX_PUBLIC_BODY = 64 * 1024
MAX_BODY = 25 * MB

CSP = "; ".join([
    "default-src 'self'",
    "script-src 'self'",
    # Svelte und fabric setzen style-Attribute
    "style-src 'self' 'unsafe-inline'",
    "font-src 'self' data: blob:",
    "img-src 'self' data: blob: https://tile.openstreetmap.org https://*.tile.opentopomap.org"
    " https://*.bayernwolke.de https://server.arcgisonline.com https://upload.wikimedia.org https://thumb.wikimedia.org https://api.iconify.design",
    "connect-src 'self' data: blob: https://api.iconify.design https://commons.wikimedia.org https://upload.wikimedia.org"
    " https://api.labelary.com",
    "worker-src 'self' blob:",
    "object-src 'none'",
    "base-uri 'none'",
    "form-action 'self'",
    "frame-ancestors 'none'",
])
HEADERS = {
    "content-security-policy": CSP,
    "x-content-type-options": "nosniff",
    "x-frame-options": "DENY",
    # OpenStreetMap verlangt einen Referer: nur die Adresse, nie der Pfad
    "referrer-policy": "strict-origin-when-cross-origin",
    "cross-origin-opener-policy": "same-origin",
    "permissions-policy": "camera=(self), geolocation=(self), microphone=(), payment=()",
}


def session_token(headers: Headers, scheme: str) -> str | None:
    cookies = cookie_parser(headers.get("cookie", ""))
    # Über HTTPS nur das geschützte: Das einfache könnte eine andere Subdomain untergeschoben haben
    return cookies.get(COOKIE_SECURE) or (cookies.get(COOKIE_PLAIN) if scheme != "https" else None)


def load_login(headers: Headers, scheme: str) -> Login | None:
    token = session_token(headers, scheme)
    if not token:
        return None
    with session_scope() as db:
        return find_session(db, token)


class SecurityMiddleware:
    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            # WebSockets gibt es nicht
            if scope["type"] == "lifespan":
                await self.app(scope, receive, send)
            return
        path, headers = scope["path"], Headers(scope=scope)
        is_api = path.startswith("/api/")

        async def send_with_headers(message) -> None:
            if message["type"] == "http.response.start":
                out = MutableHeaders(scope=message)
                for key, value in HEADERS.items():
                    out.setdefault(key, value)
                if scope["scheme"] == "https":
                    # Browser kommen ein halbes Jahr lang nur noch über HTTPS; gilt nur für diesen Namen
                    out.setdefault("strict-transport-security", "max-age=15552000")
                if is_api:
                    out.setdefault("cache-control", "no-store")
            await send(message)

        async def refuse(status: int, detail: str) -> None:
            body = json.dumps({"detail": detail}).encode()
            await send_with_headers({
                "type": "http.response.start", "status": status,
                "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())],
            })
            await send_with_headers({"type": "http.response.body", "body": body})

        if not is_api:
            await self.app(scope, receive, send_with_headers)
            return

        if scope["method"] not in SAFE_METHODS:
            # Eine fremde Webseite kann diesen Header nicht ohne CORS-Freigabe mitschicken (CSRF)
            if headers.get("x-waidlabel") != "1" or headers.get("sec-fetch-site", "same-origin") not in ("same-origin", "none"):
                await refuse(403, "Anfrage kommt nicht aus WaidLabel")
                return

        login = None
        if path not in PUBLIC:
            login = await run_in_threadpool(load_login, headers, scope["scheme"])
            if login is None:
                await refuse(401, "Bitte anmelden")
                return
        scope.setdefault("state", {})["login"] = login

        if login is None:
            limit = MAX_PUBLIC_BODY
        elif path == "/api/backup/upload" and login.is_admin:
            limit = get_settings().max_backup_mb * MB
        else:
            limit = MAX_BODY
        length = headers.get("content-length", "")
        if length.isdigit() and int(length) > limit:
            await refuse(413, "Die Daten sind zu groß")
            return
        received = 0

        async def limited_receive():
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > limit:
                    raise HTTPException(413, "Die Daten sind zu groß")
            return message

        await self.app(scope, limited_receive, send_with_headers)


# ------------------------------------------------------------------ Dependencies


def current_login(request: Request) -> Login:
    login = getattr(request.state, "login", None)
    if login is None:
        raise HTTPException(401, "Bitte anmelden")
    return login


def get_access(login: Login = Depends(current_login), db: Session = Depends(get_db)) -> Access:
    return Access(db, login)


def require_admin(request: Request) -> Login:
    login = current_login(request)
    if not login.is_admin:
        raise HTTPException(403, "Das dürfen nur Administratoren")
    return login


def require_fresh(request: Request) -> Login:
    """Heikle Aktionen: Anmeldung oder Bestätigung darf nicht lange her sein"""
    login = current_login(request)
    if not login.fresh:
        # der Header sagt der Oberfläche, dass sie nachfragen und es erneut versuchen soll
        raise HTTPException(403, "Bitte mit Passkey oder Passwort bestätigen", headers={"X-WaidLabel-Confirm": "1"})
    return login
