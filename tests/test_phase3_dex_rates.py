"""
tests/test_phase3_dex_rates.py — Batch 3.7 DEX, Rates & Currency Tools
========================================================================
KinetiFi Casper MCP Server — Python Port

Tests for tools/dex.py, tools/ft_rate.py, and tools/currency.py.
"""

from __future__ import annotations

import asyncio
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from dotenv import load_dotenv

_PROJECT_ROOT = Path(__file__).parent.parent.resolve()
load_dotenv(_PROJECT_ROOT / ".env", override=False)

def _seed_config() -> bool:
    api_key = os.getenv("CSPR_CLOUD_TESTNET_API_KEY", "")
    if not api_key:
        return False
    try:
        import utils.config as _cfg_mod
        from utils.config import ServerConfig, set_config
        _cfg_mod._config = None
        set_config(ServerConfig(network="testnet", api_key=api_key, project_root=_PROJECT_ROOT))
        return True
    except Exception:
        return False

def _make_paginated(data: list, item_count: int = None, page_count: int = 1) -> dict:
    return {
        "data": data,
        "item_count": item_count if item_count is not None else len(data),
        "page_count": page_count,
    }


# ===========================================================================
# DEX Tools Unit Tests
# ===========================================================================

class TestDexTools(unittest.IsolatedAsyncioTestCase):

    async def _call_with_mock(self, mock_return, func_name: str, *args, **kwargs):
        mock_client = MagicMock()
        mock_client.get = AsyncMock(return_value=mock_return)
        with patch("tools.dex.get_rest_client", return_value=mock_client):
            import tools.dex as td
            fn = getattr(td, func_name)
            return await fn(*args, **kwargs)

    async def test_get_dexes(self):
        payload = {"data": [{"id": 1, "name": "FriendlySwap"}]}
        result = await self._call_with_mock(payload, "get_dexes")
        self.assertIn("FriendlySwap", result)
        self.assertIn("1", result)

    async def test_get_swaps(self):
        payload = _make_paginated([{
            "transaction_hash": "tx1", "sender_hash": "s1", "token0_contract_package_hash": "t0", 
            "token1_contract_package_hash": "t1", "amount0_in": "100", "dex_id": 1
        }])
        result = await self._call_with_mock(payload, "get_swaps")
        self.assertIn("tx1", result)
        self.assertIn("s1", result)
        self.assertIn("t0", result)
        self.assertIn("t1", result)
        self.assertIn("100", result)


# ===========================================================================
# Currency Tools Unit Tests
# ===========================================================================

class TestCurrencyTools(unittest.IsolatedAsyncioTestCase):

    async def _call_with_mock(self, mock_return, func_name: str, *args, **kwargs):
        mock_client = MagicMock()
        mock_client.get = AsyncMock(return_value=mock_return)
        with patch("tools.currency.get_rest_client", return_value=mock_client):
            import tools.currency as tc
            fn = getattr(tc, func_name)
            return await fn(*args, **kwargs)

    async def test_get_current_currency_rate(self):
        payload = {"data": {"currency_id": 1, "amount": 0.05, "created": "2024-01-01T00:00:00Z"}}
        result = await self._call_with_mock(payload, "get_current_currency_rate", "1")
        self.assertIn("1", result)
        self.assertIn("0.05", result)

    async def test_get_historical_currency_rates(self):
        payload = _make_paginated([{"amount": 0.04, "created": "2023-01-01T00:00:00Z"}])
        result = await self._call_with_mock(payload, "get_historical_currency_rates", "1")
        self.assertIn("0.04", result)

    async def test_get_currencies(self):
        payload = _make_paginated([{"id": 1, "code": "USD", "type_id": 1}])
        result = await self._call_with_mock(payload, "get_currencies")
        self.assertIn("USD", result)


# ===========================================================================
# FT Rate Tools Unit Tests
# ===========================================================================

class TestFtRateTools(unittest.IsolatedAsyncioTestCase):

    async def _call_with_mock(self, mock_return, func_name: str, *args, **kwargs):
        mock_client = MagicMock()
        mock_client.get = AsyncMock(return_value=mock_return)
        with patch("tools.ft_rate.get_rest_client", return_value=mock_client):
            import tools.ft_rate as tfr
            fn = getattr(tfr, func_name)
            return await fn(*args, **kwargs)

    async def test_get_ft_rate_latest(self):
        payload = {"data": {"token_contract_package_hash": "pkg1", "currency_id": 1, "amount": 1.5}}
        result = await self._call_with_mock(payload, "get_ft_rate_latest", "pkg1")
        self.assertIn("pkg1", result)
        self.assertIn("1.5000", result)

    async def test_get_ft_rates(self):
        payload = _make_paginated([{"amount": 1.2, "currency_id": 1}])
        result = await self._call_with_mock(payload, "get_ft_rates", "pkg1")
        self.assertIn("1.2000", result)

    async def test_get_ft_daily_rate_latest(self):
        payload = {"data": {"amount": 1.4, "date": "2024-01-01"}}
        result = await self._call_with_mock(payload, "get_ft_daily_rate_latest", "pkg1")
        self.assertIn("1.4000", result)
        self.assertIn("2024-01-01", result)

    async def test_get_ft_daily_rates(self):
        payload = _make_paginated([{"amount": 1.1, "date": "2024-01-01"}])
        result = await self._call_with_mock(payload, "get_ft_daily_rates", "pkg1")
        self.assertIn("1.1000", result)
        self.assertIn("2024-01-01", result)

    async def test_get_ft_dex_rate_latest(self):
        payload = {"data": {"amount": 0.5, "target_token_contract_package_hash": "target1"}}
        result = await self._call_with_mock(payload, "get_ft_dex_rate_latest", "pkg1", "target1")
        self.assertIn("0.5000", result)
        self.assertIn("target1", result)

    async def test_get_ft_dex_rates(self):
        payload = _make_paginated([{"amount": 0.4, "target_token_contract_package_hash": "target1"}])
        result = await self._call_with_mock(payload, "get_ft_dex_rates", "pkg1", "target1")
        self.assertIn("0.4000", result)
        self.assertIn("target1", result)

    async def test_get_ft_daily_dex_rate_latest(self):
        payload = {"data": {"amount": 0.6, "date": "2024-01-01", "target_token_contract_package_hash": "target1"}}
        result = await self._call_with_mock(payload, "get_ft_daily_dex_rate_latest", "pkg1", "target1")
        self.assertIn("0.6000", result)
        self.assertIn("2024-01-01", result)

    async def test_get_ft_daily_dex_rates(self):
        payload = _make_paginated([{"amount": 0.7, "date": "2024-01-02", "target_token_contract_package_hash": "t1"}])
        result = await self._call_with_mock(payload, "get_ft_daily_dex_rates", "pkg1", "t1")
        self.assertIn("0.7000", result)
        self.assertIn("2024-01-02", result)


# ===========================================================================
# Live Integration Tests
# ===========================================================================

class TestDexRatesLive(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        if not _seed_config():
            self.skipTest("CSPR_CLOUD_TESTNET_API_KEY not configured — skipping live tests")
        from utils import client as _client_mod
        _client_mod._client_instance = None

    async def asyncTearDown(self):
        from utils.client import close_rest_client
        await close_rest_client()

    async def test_live_get_dexes(self):
        import tools.dex as td
        result = await td.get_dexes()
        print(f"\n[LIVE] get_dexes:\n{result}")
        self.assertTrue("Exchanges" in result or "found" in result.lower())

    async def test_live_get_currencies(self):
        import tools.currency as tc
        result = await tc.get_currencies()
        print(f"\n[LIVE] get_currencies:\n{result}")
        self.assertTrue("Currencies" in result or "found" in result.lower())

    async def test_live_get_current_currency_rate(self):
        import tools.currency as tc
        # 1 is generally USD
        result = await tc.get_current_currency_rate("1")
        print(f"\n[LIVE] get_current_currency_rate(1):\n{result}")
        self.assertTrue("Rate" in result or "not found" in result.lower())


if __name__ == "__main__":
    unittest.main(verbosity=2)
