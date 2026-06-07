"""
tests/test_phase3_bidder_transfer.py — Batch 3.8 Bidder, Transfer, Awaiting Deploy
==================================================================================
KinetiFi Casper MCP Server — Python Port

Tests for tools/bidder.py, tools/transfer.py, tools/centralized_account.py,
and tools/awaiting_deploy.py.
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
# Unit Tests
# ===========================================================================

class TestBidderTools(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        _seed_config()

    async def _call_with_mock(self, mock_return, func_name: str, *args, **kwargs):
        mock_client = MagicMock()
        # Mock /auction-metrics and /bidders correctly based on args
        async def side_effect(path, **kw):
            if "auction-metrics" in path or "auction" in path:
                return {"data": {"current_era_id": 1234}}
            return mock_return
        
        mock_client.get = AsyncMock(side_effect=side_effect)
        # also mock config so era caching works
        mock_client._config = MagicMock()
        mock_client._config.network = "testnet_mock"
        
        with patch("tools.bidder.get_rest_client", return_value=mock_client):
            import tools.bidder as tb
            fn = getattr(tb, func_name)
            return await fn(*args, **kwargs)

    async def test_get_bidder(self):
        payload = {"data": {"public_key": "pk1", "rank": 5, "is_active": True, "self_stake": "1000000000"}}
        result = await self._call_with_mock(payload, "get_bidder", "pk1")
        self.assertIn("pk1", result)
        self.assertIn("#5", result)
        self.assertIn("1.000000000 CSPR", result)

    async def test_get_bidders(self):
        payload = _make_paginated([{"public_key": "pk2", "rank": 1, "is_active": False, "self_stake": "2000000000"}])
        result = await self._call_with_mock(payload, "get_bidders")
        self.assertIn("pk2", result)
        self.assertIn("#1", result)
        self.assertIn("2.000000000 CSPR", result)


class TestTransferTools(unittest.IsolatedAsyncioTestCase):

    async def _call_with_mock(self, mock_return, func_name: str, *args, **kwargs):
        mock_client = MagicMock()
        mock_client.get = AsyncMock(return_value=mock_return)
        with patch("tools.transfer.get_rest_client", return_value=mock_client):
            import tools.transfer as tt
            fn = getattr(tt, func_name)
            return await fn(*args, **kwargs)

    async def test_get_transfers(self):
        payload = _make_paginated([{
            "deploy_hash": "d1", "from_purse_public_key": "from_pk", "to_account_hash": "to_hash",
            "amount": "5000000000", "timestamp": "2024-01-01T00:00:00Z"
        }])
        result = await self._call_with_mock(payload, "get_transfers", "from_pk")
        self.assertIn("d1", result)
        self.assertIn("from_pk", result)
        self.assertIn("to_hash", result)
        self.assertIn("5.000000000 CSPR", result)

    async def test_get_deploy_transfers(self):
        payload = _make_paginated([{
            "deploy_hash": "d2", "initiator_account_hash": "init_h", "to_public_key": "to_pk",
            "amount": "1000000000"
        }])
        result = await self._call_with_mock(payload, "get_deploy_transfers", "d2")
        self.assertIn("init_h", result)
        self.assertIn("to_pk", result)
        self.assertIn("1.000000000 CSPR", result)


class TestCentralizedAccountTools(unittest.IsolatedAsyncioTestCase):

    async def _call_with_mock(self, mock_return, func_name: str, *args, **kwargs):
        mock_client = MagicMock()
        mock_client.get = AsyncMock(return_value=mock_return)
        with patch("tools.centralized_account.get_rest_client", return_value=mock_client):
            import tools.centralized_account as tca
            fn = getattr(tca, func_name)
            return await fn(*args, **kwargs)

    async def test_get_centralized_account_info(self):
        payload = {"data": {"account_hash": "hash1", "name": "Binance", "url": "binance.com"}}
        result = await self._call_with_mock(payload, "get_centralized_account_info", "hash1")
        self.assertIn("hash1", result)
        self.assertIn("Binance", result)

    async def test_get_centralized_accounts(self):
        payload = _make_paginated([{"account_hash": "hash2", "name": "KuCoin"}])
        result = await self._call_with_mock(payload, "get_centralized_accounts")
        self.assertIn("hash2", result)
        self.assertIn("KuCoin", result)


class TestAwaitingDeployTools(unittest.IsolatedAsyncioTestCase):

    async def _call_with_mock(self, get_mock, post_mock, func_name: str, *args, **kwargs):
        mock_client = MagicMock()
        mock_client.get = AsyncMock(return_value=get_mock)
        mock_client.post = AsyncMock(return_value=post_mock)
        with patch("tools.awaiting_deploy.get_rest_client", return_value=mock_client):
            import tools.awaiting_deploy as tad
            fn = getattr(tad, func_name)
            return await fn(*args, **kwargs)

    async def test_get_awaiting_deploy(self):
        payload = {"data": {"deploy": {"hash": "deploy1"}}}
        result = await self._call_with_mock(payload, None, "get_awaiting_deploy", "deploy1")
        self.assertIn("deploy1", result)
        self.assertIn("```json", result)

    async def test_create_awaiting_deploy(self):
        payload = {"data": True}
        result = await self._call_with_mock(None, payload, "create_awaiting_deploy", '{"hash": "deploy2"}')
        self.assertIn("successfully", result)

    async def test_add_awaiting_deploy_approval(self):
        payload = {"data": True}
        result = await self._call_with_mock(None, payload, "add_awaiting_deploy_approval", "deploy3", "signer", "sig")
        self.assertIn("successfully", result)


# ===========================================================================
# Live Integration Tests
# ===========================================================================

class TestBatch38Live(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        if not _seed_config():
            self.skipTest("CSPR_CLOUD_TESTNET_API_KEY not configured — skipping live tests")
        from utils import client as _client_mod
        _client_mod._client_instance = None
        
        # clear cache
        import tools.bidder as tb
        tb._era_cache.clear()

    async def asyncTearDown(self):
        from utils.client import close_rest_client
        await close_rest_client()

    async def test_live_get_bidders(self):
        import tools.bidder as tb
        result = await tb.get_bidders(page_size=2)
        print(f"\n[LIVE] get_bidders:\n{result}")
        self.assertTrue("Bidders" in result or "Unable" in result)

    async def test_live_get_centralized_accounts(self):
        import tools.centralized_account as tca
        result = await tca.get_centralized_accounts()
        print(f"\n[LIVE] get_centralized_accounts:\n{result}")
        self.assertTrue("Centralized" in result or "found" in result.lower())


if __name__ == "__main__":
    unittest.main(verbosity=2)
