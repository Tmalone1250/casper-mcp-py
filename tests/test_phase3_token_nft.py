"""
tests/test_phase3_token_nft.py — Batch 3.6 Token & NFT Tools Verification
===========================================================================
KinetiFi Casper MCP Server — Python Port

Tests for tools/token.py and tools/nft.py.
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
# Token (FT) Tools Unit Tests
# ===========================================================================

class TestTokenTools(unittest.IsolatedAsyncioTestCase):

    async def _call_with_mock(self, mock_return, func_name: str, *args, **kwargs):
        mock_client = MagicMock()
        mock_client.get = AsyncMock(return_value=mock_return)
        with patch("tools.token.get_rest_client", return_value=mock_client):
            import tools.token as tt
            fn = getattr(tt, func_name)
            return await fn(*args, **kwargs)

    async def test_get_ft_token_info(self):
        payload = {
            "data": {
                "contract_package_hash": "pkg1",
                "name": "TestToken",
                "owner_public_key": "010101",
                "timestamp": "2024-01-01T00:00:00Z"
            }
        }
        result = await self._call_with_mock(payload, "get_ft_token_info", "pkg1")
        self.assertIn("TestToken", result)
        self.assertIn("010101", result)
        self.assertIn("2024-01-01", result)

    async def test_get_ft_token_info_not_found(self):
        result = await self._call_with_mock(None, "get_ft_token_info", "invalid")
        self.assertIn("not found", result.lower())

    async def test_get_ft_token_holders(self):
        payload = _make_paginated([{"owner_hash": "owner1", "balance": "1000"}])
        result = await self._call_with_mock(payload, "get_ft_token_holders", "pkg1")
        self.assertIn("owner1", result)
        self.assertIn("1000", result)

    async def test_get_account_ft_balances(self):
        payload = _make_paginated([
            {"contract_package_hash": "pkg1", "balance": "500", "contract_package": {"name": "TokenA"}}
        ])
        result = await self._call_with_mock(payload, "get_account_ft_balances", "acc1")
        self.assertIn("pkg1", result)
        self.assertIn("TokenA", result)
        self.assertIn("500", result)

    async def test_get_fungible_token_actions(self):
        payload = _make_paginated([
            {"deploy_hash": "d1", "contract_package_hash": "pkg1", "from_hash": "f1", "to_hash": "t1", "amount": "10"}
        ])
        result = await self._call_with_mock(payload, "get_fungible_token_actions")
        self.assertIn("d1", result)
        self.assertIn("f1", result)
        self.assertIn("10", result)

    async def test_get_ft_action_types(self):
        payload = {"data": [{"id": 1, "name": "mint"}]}
        result = await self._call_with_mock(payload, "get_ft_action_types")
        self.assertIn("mint", result)


# ===========================================================================
# NFT Tools Unit Tests
# ===========================================================================

class TestNftTools(unittest.IsolatedAsyncioTestCase):

    async def _call_with_mock(self, mock_return, func_name: str, *args, **kwargs):
        mock_client = MagicMock()
        mock_client.get = AsyncMock(return_value=mock_return)
        with patch("tools.nft.get_rest_client", return_value=mock_client):
            import tools.nft as tn
            fn = getattr(tn, func_name)
            return await fn(*args, **kwargs)

    async def test_get_nft_collection(self):
        payload = _make_paginated([
            {"token_id": "1", "owner_hash": "owner1", "is_burned": False, "timestamp": "2024-01-01T00:00:00Z"}
        ])
        result = await self._call_with_mock(payload, "get_nft_collection", "pkg1")
        self.assertIn("1", result)
        self.assertIn("owner1", result)
        self.assertIn("No", result)  # is_burned

    async def test_get_network_nfts(self):
        payload = _make_paginated([
            {"token_id": "2", "contract_package_hash": "pkg2", "owner_hash": "o2", "is_burned": True}
        ])
        result = await self._call_with_mock(payload, "get_network_nfts")
        self.assertIn("pkg2", result)
        self.assertIn("o2", result)
        self.assertIn("Yes", result)

    async def test_get_account_nfts(self):
        payload = _make_paginated([
            {"token_id": "3", "contract_package_hash": "pkg3", "is_burned": False, "contract_package": {"name": "Col3"}}
        ])
        result = await self._call_with_mock(payload, "get_account_nfts", "acc1")
        self.assertIn("Col3", result)
        self.assertIn("pkg3", result)

    async def test_get_nft(self):
        payload = {"data": {"token_id": "1", "contract_package_hash": "pkg1", "owner_hash": "o1", "is_burned": False}}
        result = await self._call_with_mock(payload, "get_nft", "pkg1", "1")
        self.assertIn("NFT Details", result)
        self.assertIn("pkg1", result)
        self.assertIn("o1", result)

    async def test_get_nft_not_found(self):
        result = await self._call_with_mock(None, "get_nft", "deadbeef", "1")
        self.assertIn("not found", result.lower())

    async def test_get_nft_standards(self):
        payload = {"data": [{"id": 1, "name": "CEP-78"}]}
        result = await self._call_with_mock(payload, "get_nft_standards")
        self.assertIn("CEP-78", result)

    async def test_get_nft_metadata_statuses(self):
        payload = {"data": [{"id": 1, "name": "Valid"}]}
        result = await self._call_with_mock(payload, "get_nft_metadata_statuses")
        self.assertIn("Valid", result)

    async def test_get_nft_actions_for_token(self):
        payload = _make_paginated([
            {"deploy_hash": "d1", "from_hash": "f1", "to_hash": "t1", "nft_action_id": 1}
        ])
        result = await self._call_with_mock(payload, "get_nft_actions_for_token", "pkg1", "1")
        self.assertIn("d1", result)
        self.assertIn("1", result)

    async def test_get_contract_package_nft_ownership(self):
        payload = _make_paginated([{"owner_hash": "o1", "tokens_number": 5}])
        result = await self._call_with_mock(payload, "get_contract_package_nft_ownership", "pkg1")
        self.assertIn("o1", result)
        self.assertIn("5", result)


# ===========================================================================
# Live Integration Tests
# ===========================================================================

class TestTokenNftLive(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        if not _seed_config():
            self.skipTest("CSPR_CLOUD_TESTNET_API_KEY not configured — skipping live tests")
        from utils import client as _client_mod
        _client_mod._client_instance = None

    async def asyncTearDown(self):
        from utils.client import close_rest_client
        await close_rest_client()

    async def test_live_ft_action_types(self):
        import tools.token as tt
        result = await tt.get_ft_action_types()
        # Even if 404 on testnet, the function handles it gracefully.
        print(f"\n[LIVE] get_ft_action_types:\n{result}")
        self.assertTrue("Types" in result or "found" in result.lower())

    async def test_live_get_network_nfts(self):
        import tools.nft as tn
        result = await tn.get_network_nfts(page=1, page_size=2)
        print(f"\n[LIVE] get_network_nfts:\n{result}")
        self.assertTrue("NFTs" in result or "not found" in result.lower())


if __name__ == "__main__":
    unittest.main(verbosity=2)
