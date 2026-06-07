"""
tests/test_phase3_network.py — Test Suite for Network & Status Tools (Batch 3.1)
================================================================================
KinetiFi Casper MCP Server — Python Port
"""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

# Ensure the project root is on sys.path.
_PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(_PROJECT_ROOT))

# Load .env so integration tests pick up the API key when running locally.
from dotenv import load_dotenv
load_dotenv(_PROJECT_ROOT / ".env", override=False)

# Bootstrap the config singleton before importing tools.network
from utils.config import ServerConfig, set_config
try:
    from utils.config import get_config
    get_config()
except RuntimeError:
    api_key = os.getenv("CSPR_CLOUD_TESTNET_API_KEY", "").strip() or "mock-key-123"
    cfg = ServerConfig(
        network="testnet",
        api_key=api_key,
        project_root=_PROJECT_ROOT,
    )
    set_config(cfg)

from tools.network import get_network_status, get_era_info, get_supply_info


class TestNetworkToolsUnit(unittest.IsolatedAsyncioTestCase):
    """
    Unit tests for network and supply tools.
    All calls to get_rest_client are mocked.
    """

    @patch("tools.network.get_rest_client")
    async def test_get_network_status_success(self, mock_get_client):
        mock_client = AsyncMock()
        mock_get_client.return_value = mock_client

        mock_client.get.return_value = {
            "data": {
                "current_era_id": 22489,
                "active_validator_number": 59,
                "total_bids_number": 18523,
                "active_bids_number": 59,
                "total_active_era_stake": "661360231278949916",
            }
        }

        res = await get_network_status()
        mock_client.get.assert_called_once_with("/auction-metrics")
        
        self.assertIn("## Casper Network Status (Testnet)", res)
        self.assertIn("- **Current Era:** 22489", res)
        self.assertIn("- **Active Validators:** 59", res)
        self.assertIn("- **Total Bids:** 18,523", res)
        self.assertIn("- **Active Bids:** 59", res)
        self.assertIn("- **Total Active Era Stake:** 661,360,231.278949916 CSPR", res)

    @patch("tools.network.get_rest_client")
    async def test_get_network_status_missing_data(self, mock_get_client):
        mock_client = AsyncMock()
        mock_get_client.return_value = mock_client
        mock_client.get.return_value = None

        res = await get_network_status()
        self.assertEqual(res, "Unable to retrieve network status.")

    @patch("tools.network.get_rest_client")
    async def test_get_era_info_success(self, mock_get_client):
        mock_client = AsyncMock()
        mock_get_client.return_value = mock_client

        mock_client.get.return_value = {
            "data": {
                "current_era_id": 22489,
                "active_validator_number": 59,
                "total_active_era_stake": "661360231278949916",
            }
        }

        res = await get_era_info()
        mock_client.get.assert_called_once_with("/auction-metrics")
        
        self.assertIn("## Era Information (Testnet)", res)
        self.assertIn("- **Current Era ID:** 22489", res)
        self.assertIn("- **Active Validators:** 59", res)
        self.assertIn("- **Total Active Era Stake:** 661,360,231.278949916 CSPR", res)

    @patch("tools.network.get_rest_client")
    async def test_get_era_info_missing_data(self, mock_get_client):
        mock_client = AsyncMock()
        mock_get_client.return_value = mock_client
        mock_client.get.return_value = None

        res = await get_era_info()
        self.assertEqual(res, "Unable to retrieve era info.")

    @patch("tools.network.get_rest_client")
    async def test_get_supply_info_success(self, mock_get_client):
        mock_client = AsyncMock()
        mock_get_client.return_value = mock_client

        mock_client.get.return_value = {
            "data": {
                "token": "CSPR",
                "total": 13441787755,
                "circulating": 11016274396,
                "total_annual_issuance": 0.003949780196042418,
                "annual_ecosystem_sustain_issuance": 0.0009874450490106046,
                "annual_staking_rewards_issuance": 0.0029623351470318138,
                "timestamp": 1780781085,
            }
        }

        res = await get_supply_info()
        mock_client.get.assert_called_once_with("/supply")

        self.assertIn("## CSPR Supply Information", res)
        self.assertIn("- **Token:** CSPR", res)
        self.assertIn("- **Total Supply:** 13.441787755 CSPR", res)
        self.assertIn("- **Circulating Supply:** 11.016274396 CSPR", res)
        self.assertIn("- **Total Annual Issuance:** 0.3950%", res)
        self.assertIn("- **Annual Staking Rewards Issuance:** 0.2962%", res)
        self.assertIn("- **Annual Ecosystem Sustain Issuance:** 0.0987%", res)
        self.assertIn("- **Last Updated:** 2026-06-06 21:24:45 UTC", res)

    @patch("tools.network.get_rest_client")
    async def test_get_supply_info_missing_fields(self, mock_get_client):
        mock_client = AsyncMock()
        mock_get_client.return_value = mock_client

        # API response missing optional issuance rates
        mock_client.get.return_value = {
            "data": {
                "token": "CSPR",
                "total": 13441787755,
                "circulating": 11016274396,
                "timestamp": 1780781085,
            }
        }

        res = await get_supply_info()
        self.assertIn("## CSPR Supply Information", res)
        self.assertIn("- **Token:** CSPR", res)
        self.assertIn("- **Total Supply:** 13.441787755 CSPR", res)
        self.assertIn("- **Circulating Supply:** 11.016274396 CSPR", res)
        self.assertNotIn("Annual Issuance", res)
        self.assertNotIn("Staking Rewards", res)
        self.assertIn("- **Last Updated:** 2026-06-06 21:24:45 UTC", res)

    @patch("tools.network.get_rest_client")
    async def test_get_supply_info_error(self, mock_get_client):
        mock_client = AsyncMock()
        mock_get_client.return_value = mock_client
        mock_client.get.return_value = None

        res = await get_supply_info()
        self.assertEqual(res, "Unable to retrieve supply info.")


# ---------------------------------------------------------------------------
# Integration tests (live network call to CSPR.Cloud testnet)
# ---------------------------------------------------------------------------

_TESTNET_API_KEY = (
    os.getenv("CSPR_CLOUD_TESTNET_API_KEY", "").strip()
    or os.getenv("CSPR_CLOUD_API_KEY", "").strip()
)
_INTEGRATION_SKIP_REASON = (
    "CSPR_CLOUD_TESTNET_API_KEY not set — skipping integration tests."
)


@unittest.skipUnless(_TESTNET_API_KEY, _INTEGRATION_SKIP_REASON)
class TestNetworkToolsIntegration(unittest.IsolatedAsyncioTestCase):
    """
    Live network integration tests calling testnet endpoints.
    """

    async def asyncTearDown(self):
        from utils.client import close_rest_client
        await close_rest_client()

    async def test_integration_get_network_status(self):
        res = await get_network_status()
        self.assertIsNotNone(res)
        self.assertIn("## Casper Network Status", res)
        self.assertIn("Current Era:", res)
        self.assertIn("Active Validators:", res)
        self.assertIn("Total Active Era Stake:", res)

    async def test_integration_get_era_info(self):
        res = await get_era_info()
        self.assertIsNotNone(res)
        self.assertIn("## Era Information", res)
        self.assertIn("Current Era ID:", res)
        self.assertIn("Total Active Era Stake:", res)

    async def test_integration_get_supply_info(self):
        res = await get_supply_info()
        self.assertIsNotNone(res)
        self.assertIn("## CSPR Supply Information", res)
        self.assertIn("Token:", res)
        self.assertIn("Total Supply:", res)
        self.assertIn("Circulating Supply:", res)
