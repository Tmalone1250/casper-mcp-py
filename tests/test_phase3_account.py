"""
tests/test_phase3_account.py — Batch 3.2 Account Tools Verification
=====================================================================
KinetiFi Casper MCP Server — Python Port

Tests for tools/account.py.

Live integration tests load .env directly (the same file server.py uses) and
seed ServerConfig so that get_rest_client() initialises correctly — no running
server required.  The CASPER_MCP_WALLET_PUBKEY env var is used as the live test
account, so results reflect the actual wallet on testnet.
"""

from __future__ import annotations

import asyncio
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

# ---------------------------------------------------------------------------
# Load .env before importing any project modules — mirrors what server.py does.
# ---------------------------------------------------------------------------
from dotenv import load_dotenv

_PROJECT_ROOT = Path(__file__).parent.parent.resolve()
load_dotenv(_PROJECT_ROOT / ".env", override=False)


# ---------------------------------------------------------------------------
# Fixtures — resolved from environment
# ---------------------------------------------------------------------------

# The user's real testnet wallet (CASPER_MCP_WALLET_PUBKEY in .env).
# Falls back to a known testnet account if the env var is absent.
_LIVE_WALLET_PK = os.getenv(
    "CASPER_MCP_WALLET_PUBKEY",
    "0106ca7c39cd272dbf21a86eeb3b36b7c26e2e9b94af64292419f7862936bca2ca",
)

# A known testnet account that has deploy history (used for deploy list test).
_DEPLOY_RICH_PK = "0106ca7c39cd272dbf21a86eeb3b36b7c26e2e9b94af64292419f7862936bca2ca"

# A known testnet purse belonging to the deploy-rich account.
_TESTNET_PURSE = "uref-bb9f47c30ddbe192438fad10b7db8200247529d6592af7159d92c5f3aa7716a1-007"

# Validator with a known delegator-reward history.
_TESTNET_VALIDATOR_PK = _DEPLOY_RICH_PK


# ---------------------------------------------------------------------------
# ServerConfig seeding helper (mirrors conftest / test_phase3_network pattern)
# ---------------------------------------------------------------------------

def _seed_config() -> bool:
    """
    Seed ServerConfig from environment variables so tools can call get_config().
    Returns True if the API key is available, False otherwise (skip signal).
    """
    api_key = os.getenv("CSPR_CLOUD_TESTNET_API_KEY", "")
    if not api_key:
        return False
    try:
        import utils.config as _cfg_mod
        from utils.config import ServerConfig
        # Reset singleton so we can re-seed (safe in test context).
        _cfg_mod._config = None
        from utils.config import set_config
        set_config(
            ServerConfig(
                network="testnet",
                api_key=api_key,
                project_root=_PROJECT_ROOT,
            )
        )
        return True
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_paginated(data: list, item_count: int = None, page_count: int = 1) -> dict:
    """Build a fake paginated CSPR.Cloud response."""
    return {
        "data": data,
        "item_count": item_count if item_count is not None else len(data),
        "page_count": page_count,
    }


def _make_account_data(**overrides) -> dict:
    """Return a minimal account payload (the inner 'data' dict)."""
    base = {
        "public_key": "0106ca7c39cd272dbf21a86eeb3b36b7c26e2e9b94af64292419f7862936bca2ca",
        "account_hash": "fa12d2dd5547714f8c2754d418aa8c9d59dc88780350cb4254d622e2d4ef7e69",
        "balance": "1842425114245388",
        "staked_balance": "0",
        "delegated_balance": "500000000000",
        "undelegated_balance": "0",
        "undelegating_balance": "0",
        "auction_status": None,
        "main_purse_uref": _TESTNET_PURSE,
        "cspr_name": None,
    }
    base.update(overrides)
    return base


# ---------------------------------------------------------------------------
# Unit tests — fully mocked, no network, no API key required
# ---------------------------------------------------------------------------


class TestGetAccountInfo(unittest.IsolatedAsyncioTestCase):
    """Unit tests covering all account tool functions with mocked REST calls."""

    async def _call_with_mock(self, mock_return, func_name: str, *args, **kwargs):
        mock_client = MagicMock()
        mock_client.get = AsyncMock(return_value=mock_return)
        with patch("tools.account.get_rest_client", return_value=mock_client):
            import tools.account as ta
            fn = getattr(ta, func_name)
            return await fn(*args, **kwargs)

    # -- account info --------------------------------------------------------

    async def test_account_info_full_record(self):
        """get_account_info formats all fields correctly."""
        payload = {"data": _make_account_data()}
        result = await self._call_with_mock(payload, "get_account_info", _LIVE_WALLET_PK)
        self.assertIn("## Account Information", result)
        self.assertIn("Public Key", result)
        self.assertIn("Account Hash", result)
        self.assertIn("Balance", result)
        self.assertIn("CSPR", result)
        self.assertIn("Main Purse", result)

    async def test_account_info_with_cspr_name(self):
        """CSPR.name line appears only when the field is non-empty."""
        payload = {"data": _make_account_data(cspr_name="alice.cspr")}
        result = await self._call_with_mock(payload, "get_account_info", _LIVE_WALLET_PK)
        self.assertIn("CSPR.name", result)
        self.assertIn("alice.cspr", result)

    async def test_account_info_without_cspr_name(self):
        """CSPR.name line is suppressed when the field is None."""
        payload = {"data": _make_account_data(cspr_name=None)}
        result = await self._call_with_mock(payload, "get_account_info", _LIVE_WALLET_PK)
        self.assertNotIn("CSPR.name", result)

    async def test_account_info_not_found(self):
        """404 / None response produces a clean not-found message."""
        result = await self._call_with_mock(None, "get_account_info", "badhash")
        self.assertIn("not found", result.lower())

    # -- account balance -----------------------------------------------------

    async def test_account_balance_sum(self):
        """get_account_balance sums liquid + staked + delegated with Decimal precision."""
        payload = {
            "data": _make_account_data(
                balance="1000000000",        # 1 CSPR
                staked_balance="2000000000", # 2 CSPR
                delegated_balance="3000000000",  # 3 CSPR
            )
        }
        result = await self._call_with_mock(payload, "get_account_balance", _LIVE_WALLET_PK)
        self.assertIn("## Account Balance", result)
        # Total must be exactly 6.000000000 CSPR — no float rounding drift
        self.assertIn("6.000000000 CSPR", result)

    async def test_account_balance_not_found(self):
        result = await self._call_with_mock(None, "get_account_balance", "badhash")
        self.assertIn("not found", result.lower())

    # -- account deploys -----------------------------------------------------

    async def test_account_deploys_paginated_header(self):
        """get_account_deploys emits correct header and pagination footer."""
        data = [
            {
                "deploy_hash": "aabbcc" * 10,
                "status": "executed",
                "cost": "500000000",
                "block_height": 100,
                "timestamp": "2024-01-15T12:34:56Z",
                "error_message": None,
            }
        ]
        payload = _make_paginated(data, item_count=67, page_count=34)
        result = await self._call_with_mock(payload, "get_account_deploys", _LIVE_WALLET_PK, 1, 2)
        self.assertIn("## Account Deploys", result)
        self.assertIn("67", result)
        self.assertIn("Page 1 of 34", result)

    async def test_account_deploys_shows_error_message(self):
        """Error messages surface in output when present."""
        data = [
            {
                "deploy_hash": "ff" * 32,
                "status": "failed",
                "cost": "100000000",
                "block_height": 99,
                "timestamp": "2024-01-15T10:00:00Z",
                "error_message": "Out of gas",
            }
        ]
        payload = _make_paginated(data)
        result = await self._call_with_mock(payload, "get_account_deploys", _LIVE_WALLET_PK, 1, 1)
        self.assertIn("Out of gas", result)

    async def test_account_deploys_empty(self):
        payload = _make_paginated([])
        result = await self._call_with_mock(payload, "get_account_deploys", _LIVE_WALLET_PK)
        self.assertIn("no deploys", result.lower())

    # -- account delegations -------------------------------------------------

    async def test_account_delegations_formats_validator(self):
        data = [{"validator_public_key": "01" + "aa" * 32, "stake": "5000000000000"}]
        payload = _make_paginated(data, item_count=1)
        result = await self._call_with_mock(payload, "get_account_delegations", _LIVE_WALLET_PK)
        self.assertIn("## Account Delegations", result)
        self.assertIn("Validator", result)
        self.assertIn("Staked Amount", result)
        self.assertIn("CSPR", result)

    async def test_account_delegations_empty(self):
        payload = _make_paginated([])
        result = await self._call_with_mock(payload, "get_account_delegations", _LIVE_WALLET_PK)
        self.assertIn("no delegations", result.lower())

    # -- get_accounts --------------------------------------------------------

    async def test_get_accounts_lists_multiple(self):
        data = [
            {"public_key": "01" + "aa" * 32, "account_hash": "bb" * 32, "balance": "1000000000"},
            {"public_key": "01" + "cc" * 32, "account_hash": "dd" * 32, "balance": "2000000000"},
        ]
        payload = _make_paginated(data, item_count=5000, page_count=2500)
        result = await self._call_with_mock(payload, "get_accounts", 1, 2)
        self.assertIn("## Accounts", result)
        self.assertIn("5000", result)
        self.assertIn("Page 1 of 2500", result)

    async def test_get_accounts_empty(self):
        payload = _make_paginated([])
        result = await self._call_with_mock(payload, "get_accounts")
        self.assertIn("no accounts", result.lower())

    # -- account contract packages -------------------------------------------

    async def test_get_account_contract_packages_empty(self):
        payload = _make_paginated([])
        result = await self._call_with_mock(payload, "get_account_contract_packages", _LIVE_WALLET_PK)
        self.assertIn("no contract packages", result.lower())

    async def test_get_account_contract_packages_record(self):
        data = [
            {
                "contract_package_hash": "ee" * 32,
                "name": "MyContract",
                "description": "A test contract",
                "owner_public_key": "01" + "aa" * 32,
                "timestamp": "2024-01-15T12:00:00Z",
            }
        ]
        payload = _make_paginated(data, item_count=1)
        result = await self._call_with_mock(payload, "get_account_contract_packages", _LIVE_WALLET_PK)
        self.assertIn("## Account Contract Packages", result)
        self.assertIn("MyContract", result)
        self.assertIn("A test contract", result)

    # -- delegation rewards --------------------------------------------------

    async def test_get_account_delegation_rewards_empty(self):
        payload = _make_paginated([])
        result = await self._call_with_mock(
            payload, "get_account_delegation_rewards", _LIVE_WALLET_PK
        )
        self.assertIn("no delegation rewards", result.lower())

    async def test_get_account_delegation_rewards_record(self):
        data = [
            {
                "era_id": 5000,
                "validator_public_key": "01" + "aa" * 32,
                "amount": "1500000000",
                "timestamp": "2024-01-15T12:00:00Z",
            }
        ]
        payload = _make_paginated(data, item_count=1)
        result = await self._call_with_mock(
            payload, "get_account_delegation_rewards", _LIVE_WALLET_PK
        )
        self.assertIn("## Account Delegation Rewards", result)
        self.assertIn("5000", result)
        self.assertIn("1.500000000 CSPR", result)

    # -- total delegation rewards --------------------------------------------

    async def test_get_total_account_delegation_rewards_zero(self):
        result = await self._call_with_mock(
            {"data": 0}, "get_total_account_delegation_rewards", _LIVE_WALLET_PK
        )
        self.assertIn("## Total Account Delegation Rewards", result)
        self.assertIn("0.000000000 CSPR", result)

    async def test_get_total_validator_delegator_rewards(self):
        result = await self._call_with_mock(
            {"data": 9380736120535671},
            "get_total_validator_delegator_rewards",
            _LIVE_WALLET_PK,
        )
        self.assertIn("## Total Validator Delegator Rewards", result)
        self.assertIn("CSPR", result)

    # -- undelegations -------------------------------------------------------

    async def test_get_account_undelegations_empty(self):
        payload = _make_paginated([])
        result = await self._call_with_mock(payload, "get_account_undelegations", _LIVE_WALLET_PK)
        self.assertIn("no pending undelegations", result.lower())

    async def test_get_account_undelegations_delegator_type_purse(self):
        """delegator_identifier_type_id == 1 → 'Purse'"""
        data = [
            {
                "validator_public_key": "01" + "aa" * 32,
                "amount": "3000000000",
                "era_of_creation": 4900,
                "delegator_identifier_type_id": 1,
                "bonding_purse": "uref-" + "bb" * 32 + "-007",
                "timestamp": "2024-01-10T08:00:00Z",
            }
        ]
        payload = _make_paginated(data, item_count=1)
        result = await self._call_with_mock(payload, "get_account_undelegations", _LIVE_WALLET_PK)
        self.assertIn("## Account Undelegations", result)
        self.assertIn("Purse", result)
        self.assertIn("released 7 eras later", result)

    async def test_get_account_undelegations_delegator_type_account(self):
        """delegator_identifier_type_id == 2 → 'Account'"""
        data = [
            {
                "validator_public_key": "01" + "aa" * 32,
                "amount": "3000000000",
                "era_of_creation": 4900,
                "delegator_identifier_type_id": 2,
                "bonding_purse": "uref-" + "bb" * 32 + "-007",
                "timestamp": "2024-01-10T08:00:00Z",
            }
        ]
        payload = _make_paginated(data, item_count=1)
        result = await self._call_with_mock(payload, "get_account_undelegations", _LIVE_WALLET_PK)
        self.assertIn("Account", result)

    # -- purse delegations ---------------------------------------------------

    async def test_get_purse_delegations_empty(self):
        payload = _make_paginated([])
        result = await self._call_with_mock(payload, "get_purse_delegations", _TESTNET_PURSE)
        self.assertIn("no delegations", result.lower())

    # -- purse delegation rewards --------------------------------------------

    async def test_get_purse_delegation_rewards_empty(self):
        payload = _make_paginated([])
        result = await self._call_with_mock(
            payload, "get_purse_delegation_rewards", _TESTNET_PURSE
        )
        self.assertIn("no delegation rewards", result.lower())

    # -- total purse delegation rewards --------------------------------------

    async def test_get_total_purse_delegation_rewards_zero(self):
        result = await self._call_with_mock(
            {"data": 0}, "get_total_purse_delegation_rewards", _TESTNET_PURSE
        )
        self.assertIn("## Total Purse Delegation Rewards", result)
        self.assertIn("0.000000000 CSPR", result)

    # -- page_size clamping helper -------------------------------------------

    def test_page_size_clamp_max(self):
        import tools.account as ta
        self.assertEqual(ta._page_size(9999), 250)

    def test_page_size_clamp_min(self):
        import tools.account as ta
        self.assertEqual(ta._page_size(0), 1)

    def test_page_size_passthrough(self):
        import tools.account as ta
        self.assertEqual(ta._page_size(10), 10)


# ---------------------------------------------------------------------------
# Live integration tests — hit the real CSPR.Cloud testnet API
# ---------------------------------------------------------------------------


class TestAccountToolsLive(unittest.IsolatedAsyncioTestCase):
    """
    Integration tests that call the real CSPR.Cloud testnet API.

    These tests use the API key and wallet public key from .env.
    They are skipped automatically if CSPR_CLOUD_TESTNET_API_KEY is absent.
    """

    async def asyncSetUp(self):
        """Seed config from .env before each test."""
        if not _seed_config():
            self.skipTest(
                "CSPR_CLOUD_TESTNET_API_KEY not configured in .env — skipping live tests"
            )
        # Reset the REST client singleton so each test gets a fresh session.
        from utils import client as _client_mod
        _client_mod._client_instance = None

    async def asyncTearDown(self):
        """Close the REST client session cleanly after each test."""
        from utils.client import close_rest_client
        await close_rest_client()

    # -- Wallet account (CASPER_MCP_WALLET_PUBKEY) ---------------------------

    async def test_live_get_account_info_wallet(self):
        """Live: get_account_info for the configured wallet returns valid Markdown."""
        import tools.account as ta
        result = await ta.get_account_info(_LIVE_WALLET_PK)
        print(f"\n[LIVE] get_account_info:\n{result}")
        self.assertIn("## Account Information", result)
        self.assertIn("Public Key", result)
        self.assertIn("CSPR", result)

    async def test_live_get_account_balance_wallet(self):
        """Live: get_account_balance shows a Total balance line for the wallet."""
        import tools.account as ta
        result = await ta.get_account_balance(_LIVE_WALLET_PK)
        print(f"\n[LIVE] get_account_balance:\n{result}")
        self.assertIn("## Account Balance", result)
        self.assertIn("Total", result)
        self.assertIn("CSPR", result)

    async def test_live_get_account_deploys_wallet(self):
        """Live: get_account_deploys for wallet — valid header or empty sentinel."""
        import tools.account as ta
        result = await ta.get_account_deploys(_LIVE_WALLET_PK, page=1, page_size=5)
        print(f"\n[LIVE] get_account_deploys (wallet):\n{result}")
        self.assertTrue(
            "## Account Deploys" in result or "no deploys" in result.lower(),
            f"Unexpected output: {result!r}",
        )

    async def test_live_get_account_delegations_wallet(self):
        """Live: get_account_delegations for wallet — valid header or empty sentinel."""
        import tools.account as ta
        result = await ta.get_account_delegations(_LIVE_WALLET_PK, page=1, page_size=5)
        print(f"\n[LIVE] get_account_delegations (wallet):\n{result}")
        self.assertTrue(
            "## Account Delegations" in result or "no delegations" in result.lower(),
            f"Unexpected output: {result!r}",
        )

    async def test_live_get_account_undelegations_wallet(self):
        """Live: get_account_undelegations for wallet — valid header or empty sentinel."""
        import tools.account as ta
        result = await ta.get_account_undelegations(_LIVE_WALLET_PK, page=1, page_size=5)
        print(f"\n[LIVE] get_account_undelegations (wallet):\n{result}")
        self.assertTrue(
            "## Account Undelegations" in result or "no pending undelegations" in result.lower(),
            f"Unexpected output: {result!r}",
        )

    async def test_live_get_total_account_delegation_rewards_wallet(self):
        """Live: total delegation rewards for wallet returns a CSPR value."""
        import tools.account as ta
        result = await ta.get_total_account_delegation_rewards(_LIVE_WALLET_PK)
        print(f"\n[LIVE] get_total_account_delegation_rewards (wallet):\n{result}")
        self.assertIn("## Total Account Delegation Rewards", result)
        self.assertIn("CSPR", result)

    async def test_live_get_account_contract_packages_wallet(self):
        """Live: contract packages for wallet — valid header or empty sentinel."""
        import tools.account as ta
        result = await ta.get_account_contract_packages(_LIVE_WALLET_PK, page=1, page_size=5)
        print(f"\n[LIVE] get_account_contract_packages (wallet):\n{result}")
        self.assertTrue(
            "## Account Contract Packages" in result or "no contract packages" in result.lower(),
            f"Unexpected output: {result!r}",
        )

    # -- Deploy-rich reference account (known test data) ---------------------

    async def test_live_get_account_deploys_reference(self):
        """Live: deploy-rich reference account has at least 1 deploy on testnet."""
        import tools.account as ta
        result = await ta.get_account_deploys(_DEPLOY_RICH_PK, page=1, page_size=5)
        print(f"\n[LIVE] get_account_deploys (reference):\n{result}")
        self.assertIn("## Account Deploys", result)

    async def test_live_get_total_validator_delegator_rewards(self):
        """Live: validator total-delegator-rewards returns a CSPR value (may be 0)."""
        import tools.account as ta
        result = await ta.get_total_validator_delegator_rewards(_TESTNET_VALIDATOR_PK)
        print(f"\n[LIVE] get_total_validator_delegator_rewards:\n{result}")
        self.assertIn("## Total Validator Delegator Rewards", result)
        self.assertIn("CSPR", result)

    # -- Paginated account list ----------------------------------------------

    async def test_live_get_accounts(self):
        """Live: get_accounts returns a paged list with public keys and balances."""
        import tools.account as ta
        result = await ta.get_accounts(page=1, page_size=3)
        print(f"\n[LIVE] get_accounts:\n{result}")
        self.assertIn("## Accounts", result)
        self.assertIn("Public Key", result)
        self.assertIn("CSPR", result)

    # -- Purse endpoints -----------------------------------------------------

    async def test_live_get_purse_delegations(self):
        """Live: purse delegations — valid header or empty sentinel."""
        import tools.account as ta
        result = await ta.get_purse_delegations(_TESTNET_PURSE)
        print(f"\n[LIVE] get_purse_delegations:\n{result}")
        self.assertTrue(
            "## Purse Delegations" in result or "no delegations" in result.lower(),
            f"Unexpected output: {result!r}",
        )

    async def test_live_get_total_purse_delegation_rewards(self):
        """Live: total purse delegation rewards returns a CSPR value."""
        import tools.account as ta
        result = await ta.get_total_purse_delegation_rewards(_TESTNET_PURSE)
        print(f"\n[LIVE] get_total_purse_delegation_rewards:\n{result}")
        self.assertIn("## Total Purse Delegation Rewards", result)
        self.assertIn("CSPR", result)

    # -- Not-found guard -----------------------------------------------------

    async def test_live_not_found_account(self):
        """Live: a clearly invalid identifier produces a graceful not-found message.

        CSPR.Cloud returns 404 for any account hash it cannot resolve.  We use
        a 64-char hex string that begins with 'deadbeef' — not a real account.
        The all-zeros hash is actually the genesis burn address and WILL be found.
        """
        import tools.account as ta
        NONEXISTENT = "deadbeef" + "00" * 28  # 64 hex chars, unknown hash
        result = await ta.get_account_info(NONEXISTENT)
        print(f"\n[LIVE] not_found:\n{result}")
        self.assertIn("not found", result.lower())


if __name__ == "__main__":
    unittest.main(verbosity=2)
