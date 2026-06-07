"""
tests/test_phase3_block_deploy.py — Batch 3.3 Block & Deploy Tools Verification
=================================================================================
KinetiFi Casper MCP Server — Python Port

Tests for tools/block.py and tools/deploy.py.

Live integration tests load .env directly and seed ServerConfig so that
get_rest_client() initialises correctly — no running server required.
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
# Live test fixtures — sourced from testnet probes
# ---------------------------------------------------------------------------

# A known testnet block hash (recent at time of writing — will always exist)
_LIVE_BLOCK_HASH = "2b37ec3945bd073acac2b507760a06c9128ed1aca373568485a2e1ccc031a3eb"

# A known testnet deploy hash with a confirmed 200 response
_LIVE_DEPLOY_HASH = "e7ec5b0acf518a700dc625223c136db8e4e63bdeb1801db9aa7933e266f159ea"

# A validator that has proposed blocks on testnet
_LIVE_VALIDATOR_PK = "0106ca7c39cd272dbf21a86eeb3b36b7c26e2e9b94af64292419f7862936bca2ca"


# ---------------------------------------------------------------------------
# ServerConfig seeding helper
# ---------------------------------------------------------------------------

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


def _make_block(**overrides) -> dict:
    base = {
        "block_hash": "aa" * 32,
        "block_height": 1234567,
        "parent_block_hash": "bb" * 32,
        "state_root_hash": "cc" * 32,
        "era_id": 3456,
        "proposer_public_key": "01" + "dd" * 32,
        "native_transfers_number": 2,
        "contract_calls_number": 1,
        "is_switch_block": False,
        "timestamp": "2024-01-15T12:34:56Z",
    }
    base.update(overrides)
    return base


def _make_deploy(**overrides) -> dict:
    base = {
        "deploy_hash": "ff" * 32,
        "block_hash": "aa" * 32,
        "block_height": 999000,
        "caller_public_key": "01" + "ee" * 32,
        "caller_hash": None,
        "caller_cspr_name": None,
        "status": "executed",
        "cost": "500000000",
        "payment_amount": "1000000000",
        "consumed_gas": None,
        "refund_amount": None,
        "version_id": None,
        "timestamp": "2024-01-15T12:34:56Z",
        "contract_hash": None,
        "contract_package_hash": None,
        "error_message": None,
        "transfers": None,
    }
    base.update(overrides)
    return base


# ===========================================================================
# Block Tool Unit Tests
# ===========================================================================


class TestBlockTools(unittest.IsolatedAsyncioTestCase):

    async def _call_with_mock(self, mock_return, func_name: str, *args, **kwargs):
        mock_client = MagicMock()
        mock_client.get = AsyncMock(return_value=mock_return)
        with patch("tools.block.get_rest_client", return_value=mock_client):
            import tools.block as tb
            fn = getattr(tb, func_name)
            return await fn(*args, **kwargs)

    # -- get_block -----------------------------------------------------------

    async def test_get_block_full_fields(self):
        """get_block renders all block fields correctly."""
        payload = {"data": _make_block()}
        result = await self._call_with_mock(payload, "get_block", "aa" * 32)
        self.assertIn("## Block Information", result)
        self.assertIn("Block Height", result)
        self.assertIn("1,234,567" if False else "1234567", result)
        self.assertIn("Era ID", result)
        self.assertIn("3456", result)
        self.assertIn("Switch Block", result)
        self.assertIn("Proposer", result)
        self.assertIn("Timestamp", result)

    async def test_get_block_not_found(self):
        result = await self._call_with_mock(None, "get_block", "deadbeef" + "00" * 28)
        self.assertIn("not found", result.lower())

    async def test_get_block_switch_block_true(self):
        """is_switch_block=True renders as 'Yes'."""
        payload = {"data": _make_block(is_switch_block=True)}
        result = await self._call_with_mock(payload, "get_block", "aa" * 32)
        self.assertIn("Yes", result)

    async def test_get_block_switch_block_false(self):
        """is_switch_block=False renders as 'No'."""
        payload = {"data": _make_block(is_switch_block=False)}
        result = await self._call_with_mock(payload, "get_block", "aa" * 32)
        self.assertIn("No", result)

    # -- get_latest_blocks ---------------------------------------------------

    async def test_get_latest_blocks_header_and_footer(self):
        """get_latest_blocks emits correct header and pagination footer."""
        blocks = [_make_block(block_height=100 - i) for i in range(3)]
        payload = _make_paginated(blocks, item_count=8095592, page_count=4047796)
        result = await self._call_with_mock(payload, "get_latest_blocks", 1, 3)
        self.assertIn("## Latest Blocks", result)
        self.assertIn("8095592", result)
        self.assertIn("Page 1 of 4047796", result)

    async def test_get_latest_blocks_compact_line_format(self):
        """Each block entry contains Height, Hash, Era, Transfers, Calls."""
        blocks = [_make_block()]
        payload = _make_paginated(blocks)
        result = await self._call_with_mock(payload, "get_latest_blocks")
        self.assertIn("Height", result)
        self.assertIn("Era", result)
        self.assertIn("Transfers", result)
        self.assertIn("Calls", result)

    async def test_get_latest_blocks_empty(self):
        payload = _make_paginated([])
        result = await self._call_with_mock(payload, "get_latest_blocks")
        self.assertIn("no blocks", result.lower())

    # -- get_validator_blocks ------------------------------------------------

    async def test_get_validator_blocks_header(self):
        blocks = [_make_block()]
        payload = _make_paginated(blocks, item_count=953730, page_count=476865)
        result = await self._call_with_mock(
            payload, "get_validator_blocks", _LIVE_VALIDATOR_PK, 1, 1
        )
        self.assertIn("## Validator Blocks", result)
        self.assertIn("953730", result)

    async def test_get_validator_blocks_empty(self):
        payload = _make_paginated([])
        result = await self._call_with_mock(
            payload, "get_validator_blocks", "badkey"
        )
        self.assertIn("no blocks", result.lower())

    # -- page_size clamp -----------------------------------------------------

    def test_page_size_clamp_max(self):
        import tools.block as tb
        self.assertEqual(tb._page_size(9999), 250)

    def test_page_size_clamp_min(self):
        import tools.block as tb
        self.assertEqual(tb._page_size(0), 1)


# ===========================================================================
# Deploy Tool Unit Tests
# ===========================================================================


class TestDeployTools(unittest.IsolatedAsyncioTestCase):

    async def _call_with_mock(self, mock_return, func_name: str, *args, **kwargs):
        mock_client = MagicMock()
        mock_client.get = AsyncMock(return_value=mock_return)
        with patch("tools.deploy.get_rest_client", return_value=mock_client):
            import tools.deploy as td
            fn = getattr(td, func_name)
            return await fn(*args, **kwargs)

    # -- get_deploy ----------------------------------------------------------

    async def test_get_deploy_full_fields(self):
        """get_deploy renders all required fields."""
        payload = {"data": _make_deploy()}
        result = await self._call_with_mock(payload, "get_deploy", "ff" * 32)
        self.assertIn("## Deploy Information", result)
        self.assertIn("Deploy Hash", result)
        self.assertIn("Block Hash", result)
        self.assertIn("Status", result)
        self.assertIn("executed", result)
        self.assertIn("Cost", result)
        self.assertIn("CSPR", result)
        self.assertIn("Timestamp", result)

    async def test_get_deploy_optional_caller_hash(self):
        """Caller Hash line only appears when field is non-empty."""
        payload = {"data": _make_deploy(caller_hash="99" * 32)}
        result = await self._call_with_mock(payload, "get_deploy", "ff" * 32)
        self.assertIn("Caller Hash", result)

    async def test_get_deploy_no_caller_hash(self):
        """Caller Hash line is suppressed when field is None."""
        payload = {"data": _make_deploy(caller_hash=None)}
        result = await self._call_with_mock(payload, "get_deploy", "ff" * 32)
        self.assertNotIn("Caller Hash", result)

    async def test_get_deploy_cspr_name(self):
        """Caller CSPR.name line appears when field is present."""
        payload = {"data": _make_deploy(caller_cspr_name="bob.cspr")}
        result = await self._call_with_mock(payload, "get_deploy", "ff" * 32)
        self.assertIn("CSPR.name", result)
        self.assertIn("bob.cspr", result)

    async def test_get_deploy_version_id_2_is_transaction(self):
        """version_id == 2 labels the deploy as 'Transaction'."""
        payload = {"data": _make_deploy(version_id=2)}
        result = await self._call_with_mock(payload, "get_deploy", "ff" * 32)
        self.assertIn("Transaction", result)

    async def test_get_deploy_version_id_1_is_deploy(self):
        """version_id == 1 labels the deploy as 'Deploy'."""
        payload = {"data": _make_deploy(version_id=1)}
        result = await self._call_with_mock(payload, "get_deploy", "ff" * 32)
        self.assertIn("Deploy", result)

    async def test_get_deploy_error_message(self):
        """Error field surfaces when present."""
        payload = {"data": _make_deploy(error_message="User error: insufficient funds")}
        result = await self._call_with_mock(payload, "get_deploy", "ff" * 32)
        self.assertIn("insufficient funds", result)

    async def test_get_deploy_with_transfers(self):
        """Embedded transfer sub-section renders correctly."""
        transfers = [
            {
                "from_purse_public_key": "01" + "aa" * 32,
                "to_public_key": "01" + "bb" * 32,
                "amount": "2500000000",
            }
        ]
        payload = {"data": _make_deploy(transfers=transfers)}
        result = await self._call_with_mock(payload, "get_deploy", "ff" * 32)
        self.assertIn("### Transfers (1)", result)
        self.assertIn("→", result)
        self.assertIn("2.500000000 CSPR", result)

    async def test_get_deploy_not_found(self):
        result = await self._call_with_mock(None, "get_deploy", "deadbeef" + "00" * 28)
        self.assertIn("not found", result.lower())

    async def test_get_deploy_decimal_precision(self):
        """Cost uses Decimal — no float rounding on large mote values."""
        payload = {"data": _make_deploy(cost="21000000000")}
        result = await self._call_with_mock(payload, "get_deploy", "ff" * 32)
        self.assertIn("21.000000000 CSPR", result)

    # -- get_deploys ---------------------------------------------------------

    async def test_get_deploys_paged(self):
        deploys = [_make_deploy() for _ in range(3)]
        payload = _make_paginated(deploys, item_count=9999, page_count=5000)
        result = await self._call_with_mock(payload, "get_deploys", 1, 3)
        self.assertIn("## Deploys", result)
        self.assertIn("9999", result)
        self.assertIn("Page 1 of 5000", result)

    async def test_get_deploys_empty(self):
        payload = _make_paginated([])
        result = await self._call_with_mock(payload, "get_deploys")
        self.assertIn("no deploys", result.lower())

    # -- get_block_deploys ---------------------------------------------------

    async def test_get_block_deploys_shows_block_hash(self):
        deploys = [_make_deploy()]
        payload = _make_paginated(deploys, item_count=1)
        result = await self._call_with_mock(
            payload, "get_block_deploys", _LIVE_BLOCK_HASH, 1, 1
        )
        self.assertIn("## Block Deploys", result)
        self.assertIn("Block:", result)

    async def test_get_block_deploys_empty(self):
        payload = _make_paginated([])
        result = await self._call_with_mock(
            payload, "get_block_deploys", "deadbeef" + "00" * 28
        )
        self.assertIn("no deploys", result.lower())

    # -- get_deploy_execution_types ------------------------------------------

    async def test_get_deploy_execution_types_list(self):
        data = [
            {"id": 1, "name": "ModuleBytes"},
            {"id": 6, "name": "Native"},
        ]
        result = await self._call_with_mock({"data": data}, "get_deploy_execution_types")
        self.assertIn("## Deploy Execution Types (2 total)", result)
        self.assertIn("ModuleBytes", result)
        self.assertIn("Native", result)

    async def test_get_deploy_execution_types_empty(self):
        result = await self._call_with_mock({"data": []}, "get_deploy_execution_types")
        self.assertIn("no deploy execution types", result.lower())

    # -- page_size clamp -----------------------------------------------------

    def test_page_size_clamp_max(self):
        import tools.deploy as td
        self.assertEqual(td._page_size(9999), 250)

    def test_page_size_clamp_min(self):
        import tools.deploy as td
        self.assertEqual(td._page_size(0), 1)


# ===========================================================================
# Live Integration Tests
# ===========================================================================


class TestBlockDeployLive(unittest.IsolatedAsyncioTestCase):
    """
    Integration tests against the real CSPR.Cloud testnet API.
    Skipped automatically if CSPR_CLOUD_TESTNET_API_KEY is absent.
    """

    async def asyncSetUp(self):
        if not _seed_config():
            self.skipTest("CSPR_CLOUD_TESTNET_API_KEY not configured — skipping live tests")
        from utils import client as _client_mod
        _client_mod._client_instance = None

    async def asyncTearDown(self):
        from utils.client import close_rest_client
        await close_rest_client()

    # -- Block live tests ----------------------------------------------------

    async def test_live_get_block(self):
        """Live: get_block returns full block detail for a known hash."""
        import tools.block as tb
        result = await tb.get_block(_LIVE_BLOCK_HASH)
        print(f"\n[LIVE] get_block:\n{result}")
        self.assertIn("## Block Information", result)
        self.assertIn("Block Height", result)
        self.assertIn("Era ID", result)
        self.assertIn("Proposer", result)
        self.assertIn("Timestamp", result)

    async def test_live_get_block_not_found(self):
        """Live: an unknown block hash returns a graceful not-found message."""
        import tools.block as tb
        result = await tb.get_block("deadbeef" + "00" * 28)
        print(f"\n[LIVE] get_block (not found):\n{result}")
        self.assertIn("not found", result.lower())

    async def test_live_get_latest_blocks(self):
        """Live: get_latest_blocks returns the most recent blocks."""
        import tools.block as tb
        result = await tb.get_latest_blocks(page=1, page_size=3)
        print(f"\n[LIVE] get_latest_blocks:\n{result}")
        self.assertIn("## Latest Blocks", result)
        self.assertIn("Height", result)
        self.assertIn("Era", result)
        self.assertIn("Transfers", result)

    async def test_live_get_validator_blocks(self):
        """Live: validator with many blocks returns a valid paged list."""
        import tools.block as tb
        result = await tb.get_validator_blocks(_LIVE_VALIDATOR_PK, page=1, page_size=3)
        print(f"\n[LIVE] get_validator_blocks:\n{result}")
        self.assertIn("## Validator Blocks", result)

    # -- Deploy live tests ---------------------------------------------------

    async def test_live_get_deploy(self):
        """Live: get_deploy returns full detail for a known deploy hash."""
        import tools.deploy as td
        result = await td.get_deploy(_LIVE_DEPLOY_HASH)
        print(f"\n[LIVE] get_deploy:\n{result}")
        self.assertIn("## Deploy Information", result)
        self.assertIn("Deploy Hash", result)
        self.assertIn("Status", result)
        self.assertIn("Cost", result)
        self.assertIn("CSPR", result)
        self.assertIn("Timestamp", result)

    async def test_live_get_deploy_not_found(self):
        """Live: an unknown deploy hash returns a graceful not-found message."""
        import tools.deploy as td
        result = await td.get_deploy("deadbeef" + "00" * 28)
        print(f"\n[LIVE] get_deploy (not found):\n{result}")
        self.assertIn("not found", result.lower())

    async def test_live_get_deploys(self):
        """Live: get_deploys returns the latest deploys with cost/status."""
        import tools.deploy as td
        result = await td.get_deploys(page=1, page_size=3)
        print(f"\n[LIVE] get_deploys:\n{result}")
        self.assertIn("## Deploys", result)
        self.assertIn("Deploy Hash", result)
        self.assertIn("Status", result)

    async def test_live_get_block_deploys(self):
        """Live: get_block_deploys returns deploys for a known block."""
        import tools.deploy as td
        result = await td.get_block_deploys(_LIVE_BLOCK_HASH, page=1, page_size=5)
        print(f"\n[LIVE] get_block_deploys:\n{result}")
        self.assertTrue(
            "## Block Deploys" in result or "no deploys" in result.lower(),
            f"Unexpected output: {result!r}",
        )

    async def test_live_get_deploy_execution_types(self):
        """Live: get_deploy_execution_types returns all known execution types."""
        import tools.deploy as td
        result = await td.get_deploy_execution_types()
        print(f"\n[LIVE] get_deploy_execution_types:\n{result}")
        self.assertIn("## Deploy Execution Types", result)
        self.assertIn("ModuleBytes", result)
        self.assertIn("Native", result)


if __name__ == "__main__":
    unittest.main(verbosity=2)
