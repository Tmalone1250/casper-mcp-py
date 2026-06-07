"""
Phase 2 Client Test Suite — casper-mcp-py
==========================================
Tests utils/client.py at two levels:

  1. Unit tests — mock the aiohttp session to verify error mapping,
     404 → None semantics, auth header injection, and param stripping.

  2. Integration test — performs a real GET against the CSPR.Cloud testnet
     API (requires CSPR_CLOUD_TESTNET_API_KEY in the environment or .env).
     This test is skipped automatically if no API key is found so CI without
     a key stays green.

Run all tests (unit + integration if key present):
    .venv/bin/python3 tests/test_phase2_client.py

Run unit tests only (no key needed):
    .venv/bin/python3 tests/test_phase2_client.py --unit-only
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
import unittest
from pathlib import Path
from typing import Any, Optional
from unittest.mock import AsyncMock, MagicMock, patch

# Ensure the project root is on sys.path.
sys.path.insert(0, str(Path(__file__).parent.parent))

# Load .env so integration tests pick up the API key when running locally.
from dotenv import load_dotenv
load_dotenv(Path(__file__).parent.parent / ".env", override=False)

from utils.client import CasperCloudError, CasperCloudRestClient

PASS = "\033[92mPASS\033[0m"
FAIL = "\033[91mFAIL\033[0m"
SKIP = "\033[93mSKIP\033[0m"


# ---------------------------------------------------------------------------
# Helpers: build mock aiohttp responses
# ---------------------------------------------------------------------------


def _make_mock_response(
    status: int,
    json_body: Optional[Any] = None,
    text_body: str = "",
    content_length: Optional[int] = None,
) -> MagicMock:
    """Return a mock that behaves like an aiohttp.ClientResponse."""
    mock = MagicMock()
    mock.status = status
    mock.content_length = (
        content_length
        if content_length is not None
        else (len(text_body) if text_body else (1 if json_body is not None else 0))
    )

    if json_body is not None:
        mock.json = AsyncMock(return_value=json_body)
        mock.text = AsyncMock(return_value=json.dumps(json_body))
    else:
        mock.json = AsyncMock(side_effect=Exception("no json"))
        mock.text = AsyncMock(return_value=text_body)

    # Context manager support: `async with client.request(...) as response:`
    mock.__aenter__ = AsyncMock(return_value=mock)
    mock.__aexit__ = AsyncMock(return_value=None)
    return mock


def _make_client(api_key: str = "test-key", base_url: str = "https://api.test") -> CasperCloudRestClient:
    return CasperCloudRestClient(api_key=api_key, base_url=base_url)


# ---------------------------------------------------------------------------
# Unit test: _handle_response
# ---------------------------------------------------------------------------

class TestHandleResponse(unittest.IsolatedAsyncioTestCase):
    """
    Tests CasperCloudRestClient._handle_response() in isolation.
    No real network calls are made.
    """

    async def test_200_returns_json(self):
        client = _make_client()
        mock_resp = _make_mock_response(200, json_body={"foo": "bar"})
        result = await client._handle_response(mock_resp)
        self.assertEqual(result, {"foo": "bar"})

    async def test_204_returns_none(self):
        client = _make_client()
        mock_resp = _make_mock_response(204, content_length=0)
        result = await client._handle_response(mock_resp)
        self.assertIsNone(result)

    async def test_404_returns_none(self):
        """404 is the sentinel for 'resource not found' — must return None."""
        client = _make_client()
        mock_resp = _make_mock_response(404, text_body="not found")
        result = await client._handle_response(mock_resp)
        self.assertIsNone(result)

    async def test_401_raises_auth_error(self):
        client = _make_client()
        mock_resp = _make_mock_response(401)
        with self.assertRaises(CasperCloudError) as ctx:
            await client._handle_response(mock_resp)
        self.assertIn("401", str(ctx.exception))
        self.assertIn("API key", str(ctx.exception))

    async def test_403_raises_auth_error(self):
        client = _make_client()
        mock_resp = _make_mock_response(403)
        with self.assertRaises(CasperCloudError) as ctx:
            await client._handle_response(mock_resp)
        self.assertIn("403", str(ctx.exception))

    async def test_429_raises_rate_limit_error(self):
        client = _make_client()
        mock_resp = _make_mock_response(429)
        with self.assertRaises(CasperCloudError) as ctx:
            await client._handle_response(mock_resp)
        self.assertIn("429", str(ctx.exception))
        self.assertIn("Rate", str(ctx.exception))

    async def test_500_raises_server_error(self):
        client = _make_client()
        mock_resp = _make_mock_response(500)
        with self.assertRaises(CasperCloudError) as ctx:
            await client._handle_response(mock_resp)
        self.assertIn("500", str(ctx.exception))

    async def test_503_raises_server_error(self):
        client = _make_client()
        mock_resp = _make_mock_response(503)
        with self.assertRaises(CasperCloudError) as ctx:
            await client._handle_response(mock_resp)
        self.assertIn("503", str(ctx.exception))

    async def test_422_includes_detail(self):
        """422 error should extract and include the upstream message."""
        body = {"error": {"message": "Invalid account hash format"}}
        client = _make_client()
        mock_resp = _make_mock_response(422, json_body=body)
        with self.assertRaises(CasperCloudError) as ctx:
            await client._handle_response(mock_resp)
        self.assertIn("422", str(ctx.exception))
        # The detail from the JSON body should appear
        self.assertIn("Invalid account hash format", str(ctx.exception))

    async def test_200_non_json_returns_text(self):
        """Some CSPR.cloud endpoints return plain text."""
        client = _make_client()
        mock_resp = _make_mock_response(200, text_body="plain text response", content_length=19)
        mock_resp.json = AsyncMock(side_effect=Exception("not json"))
        result = await client._handle_response(mock_resp)
        self.assertEqual(result, "plain text response")


# ---------------------------------------------------------------------------
# Unit test: URL construction and param stripping
# ---------------------------------------------------------------------------

class TestRequestConstruction(unittest.IsolatedAsyncioTestCase):
    """
    Verifies that _request() strips None params and constructs URLs correctly.
    We patch _get_client() to inject a mock RetryClient so no real HTTP
    connections are made.
    """

    async def _run_get_with_mock(self, path: str, params: dict) -> tuple[str, dict]:
        """
        Run client.get() and capture the URL and params passed to the
        underlying mock RetryClient.

        Returns (called_url, called_params).
        """
        client = _make_client(base_url="https://api.example.com")

        # Mock the context manager returned by mock_retry.request(...)
        mock_response = _make_mock_response(200, json_body={"ok": True})
        mock_cm = MagicMock()
        mock_cm.__aenter__ = AsyncMock(return_value=mock_response)
        mock_cm.__aexit__ = AsyncMock(return_value=None)

        mock_retry = MagicMock()
        mock_retry.request = MagicMock(return_value=mock_cm)

        with patch.object(client, "_get_client", new=AsyncMock(return_value=mock_retry)):
            await client.get(path, params=params)

        call_args = mock_retry.request.call_args
        called_url = call_args[0][1] if call_args[0] else call_args[1].get("url", "")
        called_params = call_args[1].get("params") or {}
        return called_url, called_params

    async def test_url_construction_leading_slash(self):
        url, _ = await self._run_get_with_mock("/accounts/abc", {})
        self.assertEqual(url, "https://api.example.com/accounts/abc")

    async def test_url_construction_no_leading_slash(self):
        url, _ = await self._run_get_with_mock("accounts/abc", {})
        self.assertEqual(url, "https://api.example.com/accounts/abc")

    async def test_none_params_stripped(self):
        """None-valued params must not be forwarded to the HTTP call."""
        _, params = await self._run_get_with_mock(
            "/items",
            {"page": 1, "filter": None, "sort": None, "limit": 10},
        )
        # None values should be absent
        self.assertNotIn("filter", params)
        self.assertNotIn("sort", params)
        # Non-None values should be present
        self.assertIn("page", params)
        self.assertIn("limit", params)

    async def test_empty_params_after_strip_becomes_none(self):
        """
        If all params are None, the underlying request should receive None
        (not an empty dict) to avoid appending '?' to the URL.
        """
        client = _make_client(base_url="https://api.example.com")
        mock_response = _make_mock_response(200, json_body={})
        mock_cm = MagicMock()
        mock_cm.__aenter__ = AsyncMock(return_value=mock_response)
        mock_cm.__aexit__ = AsyncMock(return_value=None)
        mock_retry = MagicMock()
        mock_retry.request = MagicMock(return_value=mock_cm)

        with patch.object(client, "_get_client", new=AsyncMock(return_value=mock_retry)):
            await client.get("/items", params={"a": None, "b": None})

        call_args = mock_retry.request.call_args
        called_params = call_args[1].get("params")
        self.assertIsNone(called_params)


# ---------------------------------------------------------------------------
# Unit test: session lifecycle
# ---------------------------------------------------------------------------

class TestClientLifecycle(unittest.IsolatedAsyncioTestCase):

    async def test_close_called_after_use(self):
        """close() should set _session and _retry_client to None."""
        client = _make_client()

        # Simulate opening a session by setting mock objects.
        mock_session = MagicMock()
        mock_session.closed = False
        mock_session.close = AsyncMock()
        mock_retry = MagicMock()
        mock_retry.close = AsyncMock()

        client._session = mock_session
        client._retry_client = mock_retry

        await client.close()

        mock_retry.close.assert_called_once()
        self.assertIsNone(client._session)
        self.assertIsNone(client._retry_client)

    async def test_close_idempotent_when_already_none(self):
        """close() on a freshly constructed client should not raise."""
        client = _make_client()
        await client.close()   # Should be a no-op.
        await client.close()   # Second call also safe.


# ---------------------------------------------------------------------------
# Integration test (real network)
# ---------------------------------------------------------------------------

_TESTNET_API_KEY = (
    os.getenv("CSPR_CLOUD_TESTNET_API_KEY", "").strip()
    or os.getenv("CSPR_CLOUD_API_KEY", "").strip()
)
_TESTNET_BASE_URL = "https://api.testnet.cspr.cloud"
_INTEGRATION_SKIP_REASON = (
    "CSPR_CLOUD_TESTNET_API_KEY not set — skipping integration tests. "
    "Add the key to .env to run them."
)


@unittest.skipUnless(_TESTNET_API_KEY, _INTEGRATION_SKIP_REASON)
class TestIntegration(unittest.IsolatedAsyncioTestCase):
    """
    Live network tests against the CSPR.Cloud testnet API.

    These are gated by the CSPR_CLOUD_TESTNET_API_KEY env var and are
    intended to be run manually or in CI with a valid key configured.
    """

    def setUp(self):
        self.client = CasperCloudRestClient(
            api_key=_TESTNET_API_KEY,
            base_url=_TESTNET_BASE_URL,
        )

    async def asyncTearDown(self):
        await self.client.close()

    async def test_get_recent_block(self):
        """
        GET /blocks?page=1&limit=1 — paged block list, always available.

        CSPR.Cloud testnet does NOT expose a /status endpoint.  The block
        list is the cheapest "is the API alive and authenticated?" probe.
        The response must be a non-None dict with 'data' and 'item_count'.
        """
        result = await self.client.get("/blocks", params={"page": 1, "limit": 1})
        self.assertIsNotNone(result, "Expected non-None from GET /blocks")
        self.assertIsInstance(result, dict, f"Expected dict response, got: {type(result)}")
        self.assertIn(
            "data",
            result,
            f"Response missing 'data' key. Keys present: {list(result.keys())}",
        )
        self.assertIn(
            "item_count",
            result,
            f"Response missing 'item_count' key. Keys present: {list(result.keys())}",
        )
        # There should be at least one block in testnet history.
        self.assertGreater(
            result.get("item_count", 0),
            0,
            "item_count should be > 0 on testnet",
        )

    async def test_404_returns_none(self):
        """
        A deliberately invalid hash should produce HTTP 404, which the client
        must translate to None (not raise).
        """
        result = await self.client.get(
            "/accounts/01" + "00" * 32  # Zero hash — will not exist on testnet
        )
        # Either None (404 not found) or a real account dict — both are valid.
        # What is NOT valid is a CasperCloudError propagating.
        self.assertTrue(
            result is None or isinstance(result, dict),
            f"Expected None or dict, got: {type(result)}",
        )

    async def test_bad_api_key_raises_auth_error(self):
        """
        Using an invalid API key against a real endpoint should raise
        CasperCloudError with auth-related messaging.
        """
        bad_client = CasperCloudRestClient(
            api_key="invalid-key-xxxxx",
            base_url=_TESTNET_BASE_URL,
        )
        try:
            with self.assertRaises(CasperCloudError) as ctx:
                await bad_client.get("/status")
            msg = str(ctx.exception).lower()
            # Should mention auth failure.
            self.assertTrue(
                "401" in msg or "403" in msg or "api key" in msg or "rejected" in msg,
                f"Auth error message not helpful: {msg}",
            )
        finally:
            await bad_client.close()


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------

def _run_tests(unit_only: bool = False) -> None:
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()

    unit_classes = [
        TestHandleResponse,
        TestRequestConstruction,
        TestClientLifecycle,
    ]
    for cls in unit_classes:
        suite.addTests(loader.loadTestsFromTestCase(cls))

    if not unit_only:
        suite.addTests(loader.loadTestsFromTestCase(TestIntegration))

    runner = unittest.TextTestRunner(verbosity=2, stream=sys.stdout)
    result = runner.run(suite)

    total = result.testsRun
    skipped = len(result.skipped)
    failures = len(result.failures) + len(result.errors)
    passed = total - failures - skipped

    print("\n" + "=" * 60)
    print(f"  Phase 2 Client Tests: {passed}/{total - skipped} passed | {skipped} skipped")
    if failures:
        print(f"  {FAIL} {failures} test(s) failed — see output above.")
        sys.exit(1)
    else:
        if _TESTNET_API_KEY and not unit_only:
            print(f"  {PASS} All unit + integration tests passed.")
        else:
            print(f"  {PASS} All unit tests passed. (Set CSPR_CLOUD_TESTNET_API_KEY to run integration tests.)")
    print("=" * 60)


if __name__ == "__main__":
    unit_only_flag = "--unit-only" in sys.argv
    _run_tests(unit_only=unit_only_flag)
