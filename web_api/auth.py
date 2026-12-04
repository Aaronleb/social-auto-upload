"""Optional local Token auth for web_api.

When SAU_WEB_TOKEN (or --token) is unset, auth is disabled (loopback MVP).
When set, /api/* requires Authorization: Bearer <token>; login SSE also accepts ?token=.
"""
from __future__ import annotations

import os
import secrets
from typing import Iterable

from fastapi import Request
from fastapi.responses import JSONResponse

ENV_TOKEN = "SAU_WEB_TOKEN"

# Always reachable without a token (health probes / OpenAPI / static UI).
PUBLIC_PATH_PREFIXES: tuple[str, ...] = (
    "/api/health",
    "/docs",
    "/redoc",
    "/openapi.json",
    "/assets/",
    "/vite.svg",
)


def get_configured_token() -> str | None:
    value = (os.environ.get(ENV_TOKEN) or "").strip()
    return value or None


def auth_required() -> bool:
    return get_configured_token() is not None


def extract_request_token(request: Request, *, allow_query: bool = True) -> str | None:
    header = request.headers.get("authorization") or request.headers.get("Authorization")
    if header:
        parts = header.split(" ", 1)
        if len(parts) == 2 and parts[0].lower() == "bearer" and parts[1].strip():
            return parts[1].strip()
    query_token = request.query_params.get("token") if allow_query else None
    if query_token and query_token.strip():
        return query_token.strip()
    return None


def _is_public_path(path: str) -> bool:
    if path == "/":
        return True
    for prefix in PUBLIC_PATH_PREFIXES:
        if prefix.endswith("/") and path.startswith(prefix):
            return True
        if path == prefix or path.startswith(prefix + "/"):
            return True
    return False


def tokens_match(provided: str | None, expected: str) -> bool:
    if not provided:
        return False
    # compare_digest requires equal-length strings
    if len(provided) != len(expected):
        return False
    return secrets.compare_digest(provided, expected)


async def enforce_token_auth(request: Request, call_next):
    expected = get_configured_token()
    if not expected or _is_public_path(request.url.path):
        return await call_next(request)

    if not request.url.path.startswith("/api"):
        return await call_next(request)

    provided = extract_request_token(
        request,
        allow_query=request.url.path == "/api/accounts/login/stream",
    )
    if not tokens_match(provided, expected):
        return JSONResponse(
            status_code=401,
            content={
                "detail": (
                    "Unauthorized. Set Authorization: Bearer <token> "
                    "or ?token= (for SSE). Configure SAU_WEB_TOKEN / --token on the API."
                )
            },
        )
    return await call_next(request)
