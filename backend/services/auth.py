"""Optional single-owner access token gate for private multi-device deployment.

When ACCESS_TOKEN is unset or empty, local single-machine behavior stays unchanged.
When set, all API, stream, audio, and WebSocket endpoints require the token.
"""

import base64
import hmac

from fastapi import Request, WebSocket
from fastapi.responses import JSONResponse

from config import settings

PUBLIC_PATHS = {"/", "/health", "/docs", "/redoc", "/openapi.json"}


def configured_token() -> str:
    return (settings.access_token or "").strip()


def auth_enabled() -> bool:
    return bool(configured_token())


def verify_token(candidate: str | None) -> bool:
    expected = configured_token()
    if not expected:
        return True
    if not candidate:
        return False
    return hmac.compare_digest(candidate.strip().encode(), expected.encode())


def _bearer_from_headers(headers) -> str | None:
    auth = headers.get("authorization") or ""
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    token = headers.get("x-access-token")
    return token.strip() if token else None


def extract_http_token(request: Request) -> str | None:
    return _bearer_from_headers(request.headers)


def extract_ws_token(websocket: WebSocket) -> str | None:
    auth = _bearer_from_headers(websocket.headers)
    if auth:
        return auth
    protocols = websocket.headers.get("sec-websocket-protocol", "")
    for protocol in protocols.split(","):
        value = protocol.strip()
        if value.startswith("companion-token."):
            encoded = value.removeprefix("companion-token.")
            try:
                return base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4)).decode("utf-8")
            except (ValueError, UnicodeDecodeError):
                return None
    return None


def is_public_path(path: str) -> bool:
    return path in PUBLIC_PATHS


class PrivateAccess:
    """Single-process gate. Backups need exclusive access across HTTP and calls."""

    def __init__(self, app):
        self.app = app
        self.active = 0
        self.exclusive = False

    async def __call__(self, scope, receive, send):
        if scope["type"] not in ("http", "websocket"):
            return await self.app(scope, receive, send)
        ws = scope["type"] == "websocket"
        path = scope["path"]
        if not ws and is_public_path(path):
            return await self.app(scope, receive, send)
        token = extract_ws_token(WebSocket(scope, receive, send)) if ws else extract_http_token(Request(scope))
        backup = path.startswith("/api/backup/")
        if not verify_token(token):
            status, detail = 401, "访问密钥无效"
        elif self.exclusive or (backup and self.active):
            status, detail = 409, "请结束通话并等待其他操作完成后重试"
        else:
            # Browsers require a selected subprotocol when they offered one.
            # Echo only the public identifier, never the credential.
            async def accept_protocol(event):
                if event["type"] == "websocket.accept":
                    event = dict(event, subprotocol="xiaoban")
                await send(event)

            select_protocol = ws and "xiaoban" in scope.get("subprotocols", [])
            self.active += 1
            self.exclusive = backup
            try:
                return await self.app(scope, receive, accept_protocol if select_protocol else send)
            finally:
                self.active -= 1
                self.exclusive = False
        if ws:
            return await send({"type": "websocket.close", "code": 1008})
        await JSONResponse({"detail": detail}, status_code=status)(scope, receive, send)
