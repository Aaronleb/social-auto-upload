"""python -m web_api"""
from __future__ import annotations

import argparse
import os

import uvicorn

from web_api.auth import ENV_TOKEN


def validate_bind_security(host: str, token: str | None) -> None:
    if host.strip().lower() in {"127.0.0.1", "localhost", "::1"}:
        return
    if not (token or "").strip():
        raise ValueError(f"非本机监听必须设置 API Token（--token 或 {ENV_TOKEN}）")


def main() -> None:
    parser = argparse.ArgumentParser(description="SAU web admin API")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default localhost)")
    parser.add_argument("--port", type=int, default=5409)
    parser.add_argument(
        "--token",
        default=None,
        help=(
            "Optional API token. When set, /api/* requires "
            "Authorization: Bearer <token>; login SSE accepts ?token=. "
            f"Same as env {ENV_TOKEN}."
        ),
    )
    args = parser.parse_args()
    if args.token is not None:
        os.environ[ENV_TOKEN] = args.token.strip()
    validate_bind_security(args.host, os.environ.get(ENV_TOKEN))
    uvicorn.run(
        "web_api.app:app",
        host=args.host,
        port=args.port,
        reload=False,
    )


if __name__ == "__main__":
    main()
