"""Remote execution worker: claim publish jobs from a control-plane server."""
from __future__ import annotations

import argparse
import asyncio
import json
import socket
import sys
import traceback
import urllib.error
import urllib.parse
import urllib.request
from typing import Any


class LeaseLostError(RuntimeError):
    """Raised when the control plane says this worker no longer owns the job."""


def register(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser(
        "worker",
        help="Connect to a remote SAU control plane and execute queued publish jobs locally.",
    )
    parser.add_argument(
        "--server",
        required=True,
        help="Control plane base URL, e.g. https://example.com or http://127.0.0.1:5409",
    )
    parser.add_argument(
        "--token",
        default="",
        help="SAU_WEB_TOKEN for the control plane (prefer env SAU_WEB_TOKEN).",
    )
    parser.add_argument("--name", default="", help="Worker display name.")
    parser.add_argument(
        "--poll",
        type=float,
        default=3.0,
        help="Seconds to wait when the queue is empty (default 3).",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Claim and run at most one job, then exit.",
    )
    parser.set_defaults(_sau_handler="worker")


class WorkerClient:
    def __init__(self, server: str, token: str) -> None:
        self.base = server.rstrip("/")
        self.token = token.strip()

    def _request(
        self,
        method: str,
        path: str,
        *,
        body: dict[str, Any] | None = None,
        query: dict[str, str] | None = None,
        binary: bool = False,
        timeout: float = 60,
    ) -> Any:
        url = f"{self.base}{path}"
        if query:
            url = f"{url}?{urllib.parse.urlencode(query)}"
        data = None
        headers = {"Accept": "application/json", "Cache-Control": "no-store"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                if binary:
                    return raw
                if not raw:
                    return {}
                return json.loads(raw.decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            try:
                payload = json.loads(detail)
                detail = payload.get("detail") or payload.get("msg") or detail
            except json.JSONDecodeError:
                pass
            err = RuntimeError(f"HTTP {exc.code}: {detail}")
            err.status = exc.code  # type: ignore[attr-defined]
            raise err from exc

    def register(self, name: str) -> dict[str, Any]:
        resp = self._request("POST", "/api/worker/register", body={"name": name})
        return resp.get("data") or {}

    def claim(self, worker_id: str) -> dict[str, Any] | None:
        resp = self._request(
            "POST",
            "/api/worker/claim",
            body={"worker_id": worker_id},
            timeout=30,
        )
        return resp.get("data")

    def heartbeat(self, job_id: str, worker_id: str) -> None:
        try:
            self._request(
                "POST",
                f"/api/worker/{urllib.parse.quote(job_id)}/heartbeat",
                body={"worker_id": worker_id},
                timeout=20,
            )
        except RuntimeError as exc:
            status = getattr(exc, "status", None)
            if status in {404, 409}:
                raise LeaseLostError(str(exc)) from exc
            raise

    def result(
        self,
        job_id: str,
        worker_id: str,
        *,
        status: str,
        result: Any = None,
        error: str | None = None,
    ) -> None:
        self._request(
            "POST",
            f"/api/worker/{urllib.parse.quote(job_id)}/result",
            body={
                "worker_id": worker_id,
                "status": status,
                "result": result,
                "error": error,
            },
            timeout=30,
        )

    def download_media(self, path: str) -> bytes:
        url_path = path if path.startswith("/") else f"/{path}"
        return self._request("GET", url_path, binary=True, timeout=300)


def _default_name(explicit: str) -> str:
    if explicit.strip():
        return explicit.strip()
    host = socket.gethostname() or "worker"
    return f"{host}"


def _download_job_media(client: WorkerClient, media_items: list[dict[str, str]]) -> dict[str, str]:
    """Download control-plane media into the local media library. Returns old_id → new_id."""
    from web_api.services import media_store

    mapping: dict[str, str] = {}
    for item in media_items:
        media_id = item.get("id") or ""
        path = item.get("path") or ""
        filename = item.get("filename") or media_id or "file.bin"
        if not media_id or not path:
            continue
        content = client.download_media(path)
        saved = media_store.save_upload(filename, content)
        mapping[media_id] = saved["id"]
        print(f"[worker] media {media_id[:8]}… → local {saved['id'][:8]}… ({len(content)} bytes)")
    return mapping


def _remap_payload(payload: dict[str, Any], mapping: dict[str, str]) -> dict[str, Any]:
    out = dict(payload)
    for key in (
        "file_id",
        "thumbnail_id",
        "thumbnail_landscape_id",
        "thumbnail_portrait_id",
    ):
        old = out.get(key)
        if old and old in mapping:
            out[key] = mapping[old]
    if out.get("image_ids"):
        out["image_ids"] = [mapping.get(i, i) for i in out["image_ids"]]
    return out


async def _submit_result_with_retry(
    client: WorkerClient,
    job_id: str,
    worker_id: str,
    *,
    status: str,
    result: Any = None,
    error: str | None = None,
    attempts: int = 5,
) -> bool:
    for i in range(attempts):
        try:
            await asyncio.to_thread(
                client.result,
                job_id,
                worker_id,
                status=status,
                result=result,
                error=error,
            )
            return True
        except LeaseLostError:
            print(f"[worker] lease lost while reporting {status} for {job_id[:12]}…", file=sys.stderr)
            return False
        except Exception as exc:  # noqa: BLE001
            wait = min(2 ** i, 20)
            print(
                f"[worker] result callback failed ({i + 1}/{attempts}): {exc}; retry in {wait}s",
                file=sys.stderr,
            )
            await asyncio.sleep(wait)
    return False


async def _run_one(client: WorkerClient, worker_id: str, claim: dict[str, Any]) -> str:
    from web_api.services.publisher import run_publish_job

    job = claim["job"]
    job_id = job["id"]
    payload = dict(job.get("payload") or {})
    print(
        f"[worker] claimed {job_id[:12]}… "
        f"{payload.get('platform')} / {payload.get('account')} / {payload.get('title')}"
    )

    stop = asyncio.Event()
    lost = asyncio.Event()

    async def _heartbeat() -> None:
        while not stop.is_set() and not lost.is_set():
            try:
                await asyncio.to_thread(client.heartbeat, job_id, worker_id)
            except LeaseLostError:
                lost.set()
                return
            except Exception as exc:  # noqa: BLE001
                print(f"[worker] heartbeat failed: {exc}", file=sys.stderr)
            try:
                await asyncio.wait_for(stop.wait(), timeout=20)
            except asyncio.TimeoutError:
                pass

    hb = asyncio.create_task(_heartbeat())
    outcome = "failed"
    try:
        if lost.is_set():
            raise LeaseLostError("lease lost before publish")
        mapping = await asyncio.to_thread(_download_job_media, client, claim.get("media") or [])
        if lost.is_set():
            raise LeaseLostError("lease lost during media download")
        local_payload = _remap_payload(payload, mapping)
        result = await run_publish_job(local_payload)
        if lost.is_set():
            print(
                f"[worker] publish finished but lease already lost for {job_id[:12]}…; not marking failed",
                file=sys.stderr,
            )
            return "lease_lost"
        ok = await _submit_result_with_retry(
            client,
            job_id,
            worker_id,
            status="success",
            result=result,
            error=None,
        )
        if ok:
            print(f"[worker] success {job_id[:12]}…")
            outcome = "success"
        else:
            print(
                f"[worker] publish succeeded but could not report result for {job_id[:12]}…",
                file=sys.stderr,
            )
            outcome = "report_failed"
    except LeaseLostError as exc:
        print(f"[worker] abort {job_id[:12]}…: {exc}", file=sys.stderr)
        outcome = "lease_lost"
    except Exception as exc:  # noqa: BLE001
        print(f"[worker] failed {job_id[:12]}…: {exc}\n{traceback.format_exc()}", file=sys.stderr)
        if not lost.is_set():
            await _submit_result_with_retry(
                client,
                job_id,
                worker_id,
                status="failed",
                result=None,
                error=str(exc),
            )
        outcome = "failed"
    finally:
        stop.set()
        hb.cancel()
        try:
            await hb
        except asyncio.CancelledError:
            pass
    return outcome


async def run(args: argparse.Namespace) -> int:
    import os

    token = (args.token or os.environ.get("SAU_WEB_TOKEN") or "").strip()
    if not token:
        print("[worker] missing token: set SAU_WEB_TOKEN or pass --token", file=sys.stderr)
        return 2
    client = WorkerClient(args.server, token)
    name = _default_name(args.name)
    info = await asyncio.to_thread(client.register, name)
    worker_id = info["id"]
    print(f"[worker] registered as {info.get('name')} ({worker_id[:12]}…) → {args.server}")

    last_outcome = "empty"
    while True:
        try:
            claim = await asyncio.to_thread(client.claim, worker_id)
        except Exception as exc:  # noqa: BLE001
            status = getattr(exc, "status", None)
            if status == 404:
                info = await asyncio.to_thread(client.register, name)
                worker_id = info["id"]
                print(f"[worker] re-registered ({worker_id[:12]}…)")
                continue
            print(f"[worker] claim error: {exc}; retrying", file=sys.stderr)
            await asyncio.sleep(max(1.0, float(args.poll)))
            continue
        if not claim:
            if args.once:
                print("[worker] queue empty, exiting (--once)")
                return 0 if last_outcome in {"empty", "success"} else 1
            await asyncio.sleep(max(0.5, float(args.poll)))
            continue
        last_outcome = await _run_one(client, worker_id, claim)
        if args.once:
            return 0 if last_outcome == "success" else 1
