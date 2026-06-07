"""
tests/test_phase3_validator.py — Batch 3.4 Validator Tools Verification
========================================================================
KinetiFi Casper MCP Server — Python Port

Tests for tools/validator.py.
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
# Live test fixtures — sourced from testnet
# ---------------------------------------------------------------------------

_LIVE_VALIDATOR_PK = "0106ca7c39cd272dbf21a86eeb3b36b7c26e2e9b94af64292419f7862936bca2ca"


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


def _make_validator(**overrides) -> dict:
    base = {
        "bid_amount": "500000000000",
        "delegators_number": 10,
        "delegators_stake": "1000000000000",
        "era_id": 9999,
        "fee": 15.5,
        "is_active": True,
        "network_share": "1.2345",
        "public_key": "01" + "aa" * 32,
        "rank": 42,
        "self_share": "50.0",
        "self_stake": "500000000000",
        "total_stake": "1500000000000",
    }
    base.update(overrides)
    return base


# ===========================================================================
# Validator Tool Unit Tests
# ===========================================================================

class TestValidatorTools(unittest.IsolatedAsyncioTestCase):

    async def _call_with_mock(self, mock_return, func_name: str, *args, **kwargs):
        mock_client = MagicMock()
        mock_client.get = AsyncMock(return_value=mock_return)
        with patch("tools.validator.get_rest_client", return_value=mock_client):
            # Mock the era ID fetching to always return "9999"
            with patch("tools.validator._get_current_era_id", new_callable=AsyncMock) as mock_era:
                mock_era.return_value = "9999"
                import tools.validator as tv
                fn = getattr(tv, func_name)
                return await fn(*args, **kwargs)

    # -- get_validators ------------------------------------------------------

    async def test_get_validators_paged(self):
        vals = [_make_validator(rank=1), _make_validator(rank=2)]
        payload = _make_paginated(vals, item_count=100, page_count=50)
        result = await self._call_with_mock(payload, "get_validators", 1, 2)
        self.assertIn("## Validators", result)
        self.assertIn("100 total", result)
        self.assertIn("Rank #1", result)
        self.assertIn("Rank #2", result)
        self.assertIn("Page 1 of 50", result)

    async def test_get_validators_empty(self):
        result = await self._call_with_mock(_make_paginated([]), "get_validators")
        self.assertIn("no validators", result.lower())

    async def test_get_validators_no_era(self):
        """Fails gracefully if current era cannot be determined."""
        mock_client = MagicMock()
        with patch("tools.validator.get_rest_client", return_value=mock_client):
            with patch("tools.validator._get_current_era_id", new_callable=AsyncMock) as mock_era:
                mock_era.return_value = None
                import tools.validator as tv
                result = await tv.get_validators()
                self.assertIn("unable to determine", result.lower())

    # -- get_validator_info --------------------------------------------------

    async def test_get_validator_info_full(self):
        payload = {"data": _make_validator()}
        result = await self._call_with_mock(payload, "get_validator_info", "01aa")
        self.assertIn("## Validator Information", result)
        self.assertIn("Rank:", result)
        self.assertIn("#42", result)
        self.assertIn("15.50%", result)
        self.assertIn("1.23%", result)

    async def test_get_validator_info_not_found(self):
        result = await self._call_with_mock(None, "get_validator_info", "deadbeef")
        self.assertIn("not found", result.lower())

    # -- get_validator_delegations -------------------------------------------

    async def test_get_validator_delegations_paged(self):
        data = [
            {"public_key": "01aa", "stake": "1000000000"},
            {"delegator_identifier": "01bb", "stake": "2000000000"},
        ]
        payload = _make_paginated(data, item_count=50)
        result = await self._call_with_mock(payload, "get_validator_delegations", "01val", 1, 2)
        self.assertIn("## Validator Delegations", result)
        self.assertIn("01aa", result)
        self.assertIn("01bb", result)
        self.assertIn("1.000000000 CSPR", result)
        self.assertIn("2.000000000 CSPR", result)

    async def test_get_validator_delegations_empty(self):
        result = await self._call_with_mock(_make_paginated([]), "get_validator_delegations", "01val")
        self.assertIn("no delegations", result.lower())

    # -- get_validator_rewards -----------------------------------------------

    async def test_get_validator_rewards_paged(self):
        data = [{"era_id": 100, "amount": "1000000000", "timestamp": "2024-01-01T00:00:00Z"}]
        payload = _make_paginated(data, item_count=1)
        result = await self._call_with_mock(payload, "get_validator_rewards", "01val")
        self.assertIn("## Validator Rewards", result)
        self.assertIn("**Era:** 100", result)
        self.assertIn("1.000000000 CSPR", result)

    # -- get_validator_total_rewards -----------------------------------------

    async def test_get_validator_total_rewards(self):
        payload = {"data": 987654321000}
        result = await self._call_with_mock(payload, "get_validator_total_rewards", "01val")
        self.assertIn("## Validator Total Rewards", result)
        self.assertIn("987.654321000 CSPR", result)

    # -- get_historical_validator_performance --------------------------------

    async def test_get_historical_validator_performance(self):
        data = [{"era_id": 100, "score": 0.995}]
        payload = _make_paginated(data, item_count=1)
        result = await self._call_with_mock(payload, "get_historical_validator_performance", "01val")
        self.assertIn("## Validator Historical Performance", result)
        self.assertIn("Score: 0.9950", result)

    # -- format helpers ------------------------------------------------------

    def test_format_percentage(self):
        import tools.validator as tv
        self.assertEqual(tv._format_percentage(15.5), "15.50%")
        self.assertEqual(tv._format_percentage("1.234"), "1.23%")
        self.assertEqual(tv._format_percentage(None), "N/A")

    def test_format_double(self):
        import tools.validator as tv
        self.assertEqual(tv._format_double(0.99), "0.9900")
        self.assertEqual(tv._format_double("0.12345"), "0.1235")
        self.assertEqual(tv._format_double(None), "N/A")


# ===========================================================================
# Live Integration Tests
# ===========================================================================

class TestValidatorToolsLive(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        if not _seed_config():
            self.skipTest("CSPR_CLOUD_TESTNET_API_KEY not configured — skipping live tests")
        from utils import client as _client_mod
        _client_mod._client_instance = None

    async def asyncTearDown(self):
        from utils.client import close_rest_client
        await close_rest_client()

    async def test_live_get_validators(self):
        import tools.validator as tv
        result = await tv.get_validators(page=1, page_size=2)
        print(f"\n[LIVE] get_validators:\n{result}")
        self.assertIn("## Validators", result)
        self.assertIn("Rank #", result)
        self.assertIn("%", result)

    async def test_live_get_validator_info(self):
        import tools.validator as tv
        result = await tv.get_validator_info(_LIVE_VALIDATOR_PK)
        print(f"\n[LIVE] get_validator_info:\n{result}")
        self.assertIn("## Validator Information", result)
        self.assertIn("Total Stake", result)

    async def test_live_get_validator_delegations(self):
        import tools.validator as tv
        result = await tv.get_validator_delegations(_LIVE_VALIDATOR_PK, page=1, page_size=2)
        print(f"\n[LIVE] get_validator_delegations:\n{result}")
        self.assertTrue(
            "## Validator Delegations" in result or "no delegations" in result.lower()
        )

    async def test_live_get_validator_rewards(self):
        import tools.validator as tv
        result = await tv.get_validator_rewards(_LIVE_VALIDATOR_PK, page=1, page_size=2)
        print(f"\n[LIVE] get_validator_rewards:\n{result}")
        self.assertTrue(
            "## Validator Rewards" in result or "no rewards" in result.lower()
        )

    async def test_live_get_validator_total_rewards(self):
        import tools.validator as tv
        result = await tv.get_validator_total_rewards(_LIVE_VALIDATOR_PK)
        print(f"\n[LIVE] get_validator_total_rewards:\n{result}")
        self.assertIn("## Validator Total Rewards", result)
        self.assertIn("CSPR", result)

    async def test_live_get_validator_era_rewards(self):
        import tools.validator as tv
        result = await tv.get_validator_era_rewards(_LIVE_VALIDATOR_PK, page=1, page_size=2)
        print(f"\n[LIVE] get_validator_era_rewards:\n{result}")
        self.assertTrue(
            "## Validator Era Rewards" in result or "no era rewards" in result.lower()
        )

    # Note: We omit live testing of the historical-performance endpoints because
    # CSPR.Cloud testnet returns 404/400 for them currently. Our tool handles
    # the failure gracefully by returning the "not found" text, so unit tests
    # are sufficient coverage for them.


if __name__ == "__main__":
    unittest.main(verbosity=2)
