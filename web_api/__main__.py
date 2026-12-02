"""python -m web_api"""
from __future__ import annotations

import argparse
import os

import uvicorn

from web_api.auth import ENV_TOKEN


def main() -> None:
    parser = argparse.ArgumentParser(description="SAU web admin API")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default localhost)")
    parser.add_argument("--port", type=int, default=5409)
    parser.add_argument(
        "--token",
        default=None,
        help=(
            "Optional API token. When set, /api/* requires "
            "Authorization: Bearer <token> or ?token=. "
            f"Same as env {ENV_TOKEN}."
        ),
    )
    args = parser.parse_args()
    if args.token is not None:
        os.environ[ENV_TOKEN] = args.token.strip()
    uvicorn.run(
        "web_api.app:app",
        host=args.host,
        port=args.port,
        reload=False,
    )


if __name__ == "__main__":
    main()
