"""Tests for optional SAU_WEB_TOKEN auth middleware."""
from __future__ import annotations

import os
import unittest

from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from web_api.auth import ENV_TOKEN, enforce_token_auth, extract_request_token, tokens_match


def _build_app() -> FastAPI:
    app = FastAPI()
    app.middleware("http")(enforce_token_auth)

    @app.get("/api/health")
    async def health():
        return {"ok": True}

    @app.get("/api/jobs")
    async def jobs():
        return {"jobs": []}

    return app


class WebAuthTests(unittest.TestCase):
    def tearDown(self):
        os.environ.pop(ENV_TOKEN, None)

    def test_tokens_match_rejects_length_mismatch(self):
        self.assertFalse(tokens_match("ab", "abc"))
        self.assertTrue(tokens_match("secret", "secret"))

    def test_no_token_allows_all(self):
        os.environ.pop(ENV_TOKEN, None)
        client = TestClient(_build_app())
        self.assertEqual(client.get("/api/jobs").status_code, 200)

    def test_token_required_blocks_api_without_header(self):
        os.environ[ENV_TOKEN] = "s3cret"
        client = TestClient(_build_app())
        resp = client.get("/api/jobs")
        self.assertEqual(resp.status_code, 401)
        self.assertIn("Unauthorized", resp.json()["detail"])

    def test_health_stays_public_when_token_set(self):
        os.environ[ENV_TOKEN] = "s3cret"
        client = TestClient(_build_app())
        self.assertEqual(client.get("/api/health").status_code, 200)

    def test_bearer_header_unlocks_api(self):
        os.environ[ENV_TOKEN] = "s3cret"
        client = TestClient(_build_app())
        resp = client.get("/api/jobs", headers={"Authorization": "Bearer s3cret"})
        self.assertEqual(resp.status_code, 200)

    def test_query_token_unlocks_api_for_sse(self):
        os.environ[ENV_TOKEN] = "s3cret"
        client = TestClient(_build_app())
        resp = client.get("/api/jobs?token=s3cret")
        self.assertEqual(resp.status_code, 200)

    def test_wrong_token_rejected(self):
        os.environ[ENV_TOKEN] = "s3cret"
        client = TestClient(_build_app())
        resp = client.get("/api/jobs", headers={"Authorization": "Bearer nope"})
        self.assertEqual(resp.status_code, 401)


class ExtractTokenTests(unittest.TestCase):
    def test_extract_bearer_and_query(self):
        req = Request(
            {
                "type": "http",
                "method": "GET",
                "path": "/api/x",
                "headers": [(b"authorization", b"Bearer abc")],
                "query_string": b"",
            }
        )
        self.assertEqual(extract_request_token(req), "abc")

        req2 = Request(
            {
                "type": "http",
                "method": "GET",
                "path": "/api/x",
                "headers": [],
                "query_string": b"token=xyz",
            }
        )
        self.assertEqual(extract_request_token(req2), "xyz")


if __name__ == "__main__":
    unittest.main()
