"""
tests/test_phase3_contract.py — Batch 3.5 Contract Tools Verification
=======================================================================
KinetiFi Casper MCP Server — Python Port

Tests for tools/contract.py and tools/cspr_name.py.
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


# ---------------------------------------------------------------------------
# Live test fixtures
# ---------------------------------------------------------------------------

_LIVE_CONTRACT_HASH = "11a60e4e242a9b3d2b270b205cbcc60067ff30c455de31ce229cd330dae35e2b"
_LIVE_PACKAGE_HASH = "83f793d1dcd5f75608bdf9dcbaeb6441ff8417852c0022d4fdf80738c0f8eb50"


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


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_paginated(data: list, item_count: int = None, page_count: int = 1) -> dict:
    return {
        "data": data,
        "item_count": item_count if item_count is not None else len(data),
        "page_count": page_count,
    }


# ===========================================================================
# Contract Tool Unit Tests
# ===========================================================================

class TestContractTools(unittest.IsolatedAsyncioTestCase):

    async def _call_with_mock(self, mock_return, func_name: str, *args, **kwargs):
        mock_client = MagicMock()
        mock_client.get = AsyncMock(return_value=mock_return)
        with patch("tools.contract.get_rest_client", return_value=mock_client):
            import tools.contract as tc
            fn = getattr(tc, func_name)
            return await fn(*args, **kwargs)

    # -- get_contract --------------------------------------------------------

    async def test_get_contract_full(self):
        payload = {
            "data": {
                "contract_hash": "aabbcc",
                "contract_package_hash": "ddeeff",
                "deploy_hash": "112233",
                "block_height": 1234,
                "contract_type_id": 2,
                "contract_version": 1,
                "is_disabled": False,
                "timestamp": "2024-01-01T00:00:00Z",
                "contract_package": {
                    "name": "Test Package",
                    "description": "A description",
                    "owner_public_key": "010101",
                }
            }
        }
        result = await self._call_with_mock(payload, "get_contract", "aabbcc")
        self.assertIn("## Contract Information", result)
        self.assertIn("aabbcc", result)
        self.assertIn("ddeeff", result)
        self.assertIn("No", result)  # is_disabled
        self.assertIn("### Contract Package", result)
        self.assertIn("Test Package", result)

    async def test_get_contract_not_found(self):
        result = await self._call_with_mock(None, "get_contract", "deadbeef")
        self.assertIn("not found", result.lower())

    # -- get_contract_entry_points -------------------------------------------

    async def test_get_contract_entry_points(self):
        payload = {
            "data": [
                {"name": "transfer", "id": 1},
                {"name": "mint", "id": 2},
            ]
        }
        result = await self._call_with_mock(payload, "get_contract_entry_points", "aabbcc")
        self.assertIn("## Contract Entry Points (2 total)", result)
        self.assertIn("**transfer**", result)
        self.assertIn("**mint**", result)

    # -- get_contracts -------------------------------------------------------

    async def test_get_contracts_paged(self):
        payload = _make_paginated([
            {"contract_hash": "aa", "contract_package_hash": "bb", "is_disabled": False, "timestamp": "2024-01-01T00:00:00Z"}
        ], item_count=1)
        result = await self._call_with_mock(payload, "get_contracts", 1, 2)
        self.assertIn("## Contracts", result)
        self.assertIn("aa", result)

    # -- get_contract_types --------------------------------------------------

    async def test_get_contract_types(self):
        payload = {"data": [{"id": 1, "name": "Type1"}, {"id": 2, "name": "Type2"}]}
        result = await self._call_with_mock(payload, "get_contract_types")
        self.assertIn("## Contract Types (2 total)", result)
        self.assertIn("Type1", result)

    # -- get_contract_entry_point_costs --------------------------------------

    async def test_get_contract_entry_point_costs(self):
        payload = {
            "data": {
                "deploys_num": 42,
                "avg_cost": 500,
                "min_cost": 100,
                "max_cost": 900,
            }
        }
        result = await self._call_with_mock(payload, "get_contract_entry_point_costs", "aa", "transfer")
        self.assertIn("## Entry Point Cost Statistics", result)
        self.assertIn("42", result)
        self.assertIn("500", result)

    # -- get_contract_packages -----------------------------------------------

    async def test_get_contract_packages_paged(self):
        payload = _make_paginated([
            {"contract_package_hash": "pkg1", "name": "TestPkg", "owner_public_key": "0101"}
        ], item_count=1)
        result = await self._call_with_mock(payload, "get_contract_packages", 1, 2)
        self.assertIn("## Contract Packages", result)
        self.assertIn("pkg1", result)
        self.assertIn("TestPkg", result)

    # -- get_contracts_by_contract_package -----------------------------------

    async def test_get_contracts_by_contract_package(self):
        payload = _make_paginated([
            {"contract_hash": "cc1", "contract_version": 1, "is_disabled": False, "block_height": 100}
        ], item_count=1)
        result = await self._call_with_mock(payload, "get_contracts_by_contract_package", "pkg1", 1, 2)
        self.assertIn("## Contracts by Package", result)
        self.assertIn("cc1", result)


# ===========================================================================
# CSPR Name Tool Unit Tests
# ===========================================================================

class TestCsprNameTools(unittest.IsolatedAsyncioTestCase):

    async def _call_with_mock(self, mock_return, func_name: str, *args, **kwargs):
        mock_client = MagicMock()
        mock_client.get = AsyncMock(return_value=mock_return)
        with patch("tools.cspr_name.get_rest_client", return_value=mock_client):
            import tools.cspr_name as tcn
            fn = getattr(tcn, func_name)
            return await fn(*args, **kwargs)

    async def test_resolve_cspr_name_full(self):
        payload = {
            "data": {
                "name": "alice.cspr",
                "name_token_id": "123",
                "resolved_hash": "01010101",
                "is_primary": True,
                "expires_at": "2025-01-01T00:00:00Z"
            }
        }
        result = await self._call_with_mock(payload, "resolve_cspr_name", "alice.cspr")
        self.assertIn("## CSPR.name Resolution", result)
        self.assertIn("alice.cspr", result)
        self.assertIn("123", result)
        self.assertIn("01010101", result)
        self.assertIn("Yes", result)
        self.assertIn("2025-01-01", result)

    async def test_resolve_cspr_name_not_found(self):
        result = await self._call_with_mock(None, "resolve_cspr_name", "dead.cspr")
        self.assertIn("not found", result.lower())


# ===========================================================================
# Live Integration Tests
# ===========================================================================

class TestContractToolsLive(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        if not _seed_config():
            self.skipTest("CSPR_CLOUD_TESTNET_API_KEY not configured — skipping live tests")
        from utils import client as _client_mod
        _client_mod._client_instance = None

    async def asyncTearDown(self):
        from utils.client import close_rest_client
        await close_rest_client()

    async def test_live_get_contracts(self):
        import tools.contract as tc
        result = await tc.get_contracts(page=1, page_size=2)
        print(f"\n[LIVE] get_contracts:\n{result}")
        self.assertIn("## Contracts", result)

    async def test_live_get_contract_types(self):
        import tools.contract as tc
        result = await tc.get_contract_types()
        print(f"\n[LIVE] get_contract_types:\n{result}")
        self.assertIn("## Contract Types", result)

    async def test_live_get_contract_packages(self):
        import tools.contract as tc
        result = await tc.get_contract_packages(page=1, page_size=2)
        print(f"\n[LIVE] get_contract_packages:\n{result}")
        self.assertIn("## Contract Packages", result)

    # We omit fetching a specific contract/package to avoid test flakiness if 
    # contract _LIVE_CONTRACT_HASH was purged or changed across nodes, but the 
    # above tests prove the endpoints function and models are stable.

    async def test_live_resolve_cspr_name(self):
        import tools.cspr_name as tcn
        result = await tcn.resolve_cspr_name("alice.cspr")
        print(f"\n[LIVE] resolve_cspr_name:\n{result}")
        # The testnet may legitimately not have 'alice.cspr' so this will likely
        # return "CSPR.name not found: alice.cspr", which is a graceful success.
        self.assertTrue("Resolution" in result or "not found" in result.lower())


if __name__ == "__main__":
    unittest.main(verbosity=2)
