"""python -m web_api"""
from __future__ import annotations

import argparse

import uvicorn


def main() -> None:
    parser = argparse.ArgumentParser(description="SAU web admin API")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default localhost)")
    parser.add_argument("--port", type=int, default=5409)
    args = parser.parse_args()
    uvicorn.run(
        "web_api.app:app",
        host=args.host,
        port=args.port,
        reload=False,
    )


if __name__ == "__main__":
    main()
