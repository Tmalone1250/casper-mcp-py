"""
utils/client.py — CSPR.Cloud REST API Client
=============================================
KinetiFi Casper MCP Server — Python Port

Provides CasperCloudRestClient: an async HTTP client backed by aiohttp with
automatic retry-with-exponential-backoff on transient failures.

Design rules (from .ai_rules):
  - Async-first: all I/O uses aiohttp coroutines.
  - Error messages are agent-safe: never expose raw stack traces or secrets.
  - A module-level singleton is managed here; the lifespan context in
    server.py calls close_rest_client() at shutdown to drain the
    aiohttp connector.
  - Authentication: the CSPR.Cloud API key is sent in the 
    "Authorization" header on every request.
  - The client is intentionally thin — it performs no Casper-domain parsing.
    Formatting lives in utils/formatting.py; business logic lives in tools/.
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Optional, Union

import aiohttp
from aiohttp_retry import ExponentialRetry, RetryClient

from utils.config import get_config

logger = logging.getLogger("casper_mcp.client")


# ---------------------------------------------------------------------------
# Public exception
# ---------------------------------------------------------------------------


class CasperCloudError(Exception):
    """
    Raised for all CSPR.Cloud API errors.

    The message is always agent-safe (no raw secrets, no internal details).
    Callers may display this string directly to the LLM / user.
    """


# ---------------------------------------------------------------------------
# REST Client
# ---------------------------------------------------------------------------


class CasperCloudRestClient:
    """
    Async HTTP client for the CSPR.Cloud REST API.

    Lifecycle
    ---------
    - Constructed with api_key and base_url.
    - The underlying aiohttp.ClientSession is created lazily on first request
      so the client is safe to construct at import time.
    - Call await client.close() (or close_rest_client() for the singleton)
      at server shutdown to drain the connection pool.

    Retry strategy
    --------------
    Transient failures (HTTP 429, 500–504, network errors) are retried up to
    3 times with exponential back-off starting at 0.5 s.

    Error mapping
    -------------
    All upstream errors are translated into CasperCloudError with a clear,
    agent-facing message so tool implementations can surface them directly.

    Usage
    -----
    Prefer the module-level singleton via get_rest_client():

        client = get_rest_client()
        data = await client.get("/accounts/{account_hash}")
    """

    # -- Constructor ---------------------------------------------------------

    def __init__(self, api_key: str, base_url: str) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._session: Optional[aiohttp.ClientSession] = None
        self._retry_client: Optional[RetryClient] = None

    # -- Session management --------------------------------------------------

    async def _get_client(self) -> RetryClient:
        """Return (or lazily create) the aiohttp RetryClient."""
        if self._session is None or self._session.closed:
            timeout = aiohttp.ClientTimeout(
                total=30.0,     # total request timeout (s)
                connect=10.0,   # TCP connect timeout (s)
            )
            self._session = aiohttp.ClientSession(
                headers={
                    "Authorization": self._api_key,
                    "Accept": "application/json",
                    "User-Agent": "casper-mcp-py/0.1 KinetiFi",
                },
                timeout=timeout,
            )
            retry_options = ExponentialRetry(
                attempts=3,
                start_timeout=0.5,
                max_timeout=4.0,
                factor=2.0,
                statuses={429, 500, 502, 503, 504},
                exceptions={
                    aiohttp.ServerConnectionError,
                    aiohttp.ServerTimeoutError,
                },
            )
            self._retry_client = RetryClient(
                client_session=self._session,
                retry_options=retry_options,
                raise_for_status=False,  # We handle status codes ourselves
            )
        return self._retry_client

    async def close(self) -> None:
        """Close the underlying aiohttp session and connector."""
        if self._retry_client is not None:
            await self._retry_client.close()
            self._retry_client = None
        if self._session is not None and not self._session.closed:
            await self._session.close()
            self._session = None

    # -- Public HTTP methods -------------------------------------------------

    async def get(
        self,
        path: str,
        params: Optional[dict[str, Any]] = None,
    ) -> Any:
        """
        Perform a GET request against the CSPR.Cloud REST API.

        Args:
            path:   URL path (e.g. "/accounts/{hash}"). Leading slash optional.
            params: Query parameters dict.  None values are stripped.

        Returns:
            Parsed JSON response body (dict, list, or scalar).

        Raises:
            CasperCloudError: For any HTTP or network error.
        """
        return await self._request("GET", path, params=params)

    async def post(
        self,
        path: str,
        json_data: Optional[Any] = None,
        params: Optional[dict[str, Any]] = None,
    ) -> Any:
        """
        Perform a POST request against the CSPR.Cloud REST API.

        Args:
            path:      URL path.
            json_data: Request body (will be JSON-serialised).
            params:    Query parameters dict.

        Returns:
            Parsed JSON response body.

        Raises:
            CasperCloudError: For any HTTP or network error.
        """
        return await self._request("POST", path, json_data=json_data, params=params)

    # -- Internal request dispatcher -----------------------------------------

    async def _request(
        self,
        method: str,
        path: str,
        params: Optional[dict[str, Any]] = None,
        json_data: Optional[Any] = None,
    ) -> Any:
        url = f"{self._base_url}/{path.lstrip('/')}"

        # Strip None values from query params so callers can pass optional
        # params without conditional logic.
        if params:
            params = {k: str(v) for k, v in params.items() if v is not None}
            if not params:
                params = None

        client = await self._get_client()

        try:
            async with client.request(
                method,
                url,
                params=params,
                json=json_data,
            ) as response:
                return await self._handle_response(response)
        except CasperCloudError:
            raise  # Already formatted — pass through.
        except aiohttp.ClientConnectionError as exc:
            raise CasperCloudError(
                "Network connection to CSPR.Cloud failed. "
                "Check your internet connection and try again."
            ) from exc
        except asyncio.TimeoutError as exc:
            raise CasperCloudError(
                "Request to CSPR.Cloud timed out (30 s). "
                "The network may be congested — please retry."
            ) from exc
        except aiohttp.ClientError as exc:
            # Catch-all for unexpected aiohttp errors.
            raise CasperCloudError(
                "An unexpected network error occurred while contacting CSPR.Cloud."
            ) from exc

    # -- Response handling ---------------------------------------------------

    async def _handle_response(self, response: aiohttp.ClientResponse) -> Any:
        """
        Inspect the HTTP response and either return parsed JSON or raise
        a CasperCloudError with an agent-safe message.

        404 responses are treated as "not found" and return None so that
        tool code can simply check `if result is None:`.
        """
        status = response.status

        # -- Success ---------------------------------------------------------
        if 200 <= status < 300:
            # Some endpoints return 204 No Content.
            if status == 204 or response.content_length == 0:
                return None
            try:
                return await response.json(content_type=None)
            except Exception:  # noqa: BLE001
                # Fall back to raw text for non-JSON responses.
                try:
                    return await response.text()
                except Exception:  # noqa: BLE001
                    return None

        # -- Not found -------------------------------------------------------
        if status == 404:
            return None  # Callers check `if data is None:` for missing items.

        # -- Client errors ---------------------------------------------------
        if status in (401, 403):
            raise CasperCloudError(
                "CSPR.Cloud rejected the API key (HTTP 401/403). "
                "Verify CSPR_CLOUD_TESTNET_API_KEY in your .env file and "
                "check your subscription plan at https://cspr.cloud."
            )

        if status == 422:
            detail = await self._extract_error_detail(response)
            msg = f"CSPR.Cloud rejected the request parameters (HTTP 422)."
            if detail:
                msg += f" Detail: {detail}"
            raise CasperCloudError(msg)

        if status == 429:
            raise CasperCloudError(
                "Rate limited by CSPR.Cloud (HTTP 429). "
                "Reduce request frequency and retry shortly."
            )

        # -- Server errors ---------------------------------------------------
        if status >= 500:
            raise CasperCloudError(
                f"CSPR.Cloud is temporarily unavailable (HTTP {status}). "
                "Please retry in a few moments."
            )

        # -- Unexpected status -----------------------------------------------
        detail = await self._extract_error_detail(response)
        msg = f"Unexpected response from CSPR.Cloud (HTTP {status})."
        if detail:
            msg += f" Detail: {detail}"
        raise CasperCloudError(msg)

    @staticmethod
    async def _extract_error_detail(response: aiohttp.ClientResponse) -> str:
        """
        Attempt to extract a short, safe error detail from the response body.

        Tries JSON first (looks for .error.message, .message, .detail),
        then falls back to raw text.  Truncates to 300 chars.
        """
        try:
            body = await response.json(content_type=None)
            if isinstance(body, dict):
                # Common CSPR.Cloud error shapes
                for path in (
                    ("error", "message"),
                    ("error", "code"),
                    ("message",),
                    ("detail",),
                ):
                    val = body
                    for key in path:
                        if isinstance(val, dict):
                            val = val.get(key)
                        else:
                            val = None
                            break
                    if isinstance(val, str) and val:
                        return val[:300]
        except Exception:  # noqa: BLE001
            pass
        try:
            text = await response.text()
            return text[:300].strip()
        except Exception:  # noqa: BLE001
            return ""


# ---------------------------------------------------------------------------
# Module-level singleton
# ---------------------------------------------------------------------------

_client_instance: Optional[CasperCloudRestClient] = None


def get_rest_client() -> CasperCloudRestClient:
    """
    Return the module-level CasperCloudRestClient singleton.

    The client is created lazily on first call, using the ServerConfig
    singleton initialised by server.py.  This means tool modules can safely
    call get_rest_client() at decoration time without worrying about import
    order.

    Raises:
        RuntimeError: If called before server.py has called set_config().
    """
    global _client_instance  # noqa: PLW0603
    if _client_instance is None:
        cfg = get_config()
        _client_instance = CasperCloudRestClient(
            api_key=cfg.api_key,
            base_url=cfg.cspr_cloud_base_url,
        )
        logger.debug(
            "CasperCloudRestClient initialised | base_url=%s",
            cfg.cspr_cloud_base_url,
        )
    return _client_instance


async def close_rest_client() -> None:
    """
    Gracefully close the global CasperCloudRestClient session.

    Called by server.py's lifespan context manager at shutdown to drain
    the aiohttp connector and avoid ResourceWarning in tests.
    """
    global _client_instance  # noqa: PLW0603
    if _client_instance is not None:
        await _client_instance.close()
        _client_instance = None
        logger.debug("CasperCloudRestClient session closed.")
