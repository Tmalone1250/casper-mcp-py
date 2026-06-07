"""
tools/account.py — Account Detail Tools
=========================================
KinetiFi Casper MCP Server — Python Port

Exposes read-only tools to query Casper Network account information,
balances, deploys, delegations, undelegations, rewards, and contract
packages via the CSPR.Cloud REST API.

All financial values use Decimal arithmetic (via utils/formatting.py)
to preserve mote-level precision.
"""

from __future__ import annotations

from server import mcp
from utils.client import get_rest_client
from utils.formatting import (
    format_hash,
    format_number,
    format_timestamp,
    motes_to_cspr,
    safe_get,
    sum_motes,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_PAGE_HARD_MAX = 250


def _page_size(requested: int) -> int:
    """Clamp page size to the CSPR.Cloud hard maximum of 250."""
    return min(max(1, requested), _PAGE_HARD_MAX)


def _pagination_footer(page: int, result: dict) -> str:
    page_count = safe_get(result, "page_count", default="?")
    return f"\nPage {page} of {page_count}"


# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------


@mcp.tool()
async def get_account_info(account_identifier: str) -> str:
    """
    Get detailed information about a Casper Network account by public key or
    account hash, including balance, staking info, and delegation status.

    Args:
        account_identifier: The public key or account hash of the account.
    """
    client = get_rest_client()
    result = await client.get(f"/accounts/{account_identifier}")

    if result is None:
        return f"Account not found: {account_identifier}"

    account = safe_get(result, "data", default=result)
    if not account:
        return f"Account not found: {account_identifier}"

    lines = [
        "## Account Information",
        f"- **Public Key:** {format_hash(safe_get(account, 'public_key'))}",
        f"- **Account Hash:** {format_hash(safe_get(account, 'account_hash'))}",
        f"- **Balance:** {motes_to_cspr(safe_get(account, 'balance'))}",
        f"- **Staked Balance:** {motes_to_cspr(safe_get(account, 'staked_balance'))}",
        f"- **Delegated Balance:** {motes_to_cspr(safe_get(account, 'delegated_balance'))}",
        f"- **Undelegated Balance:** {motes_to_cspr(safe_get(account, 'undelegated_balance'))}",
        f"- **Undelegating Balance:** {motes_to_cspr(safe_get(account, 'undelegating_balance'))}",
        f"- **Auction Status:** {safe_get(account, 'auction_status') or 'N/A'}",
        f"- **Main Purse:** {format_hash(safe_get(account, 'main_purse_uref'))}",
    ]

    cspr_name = account.get("cspr_name") if isinstance(account, dict) else None
    if cspr_name:
        lines.append(f"- **CSPR.name:** {cspr_name}")

    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_account_balance(account_identifier: str) -> str:
    """
    Get the CSPR balance breakdown of a Casper Network account.

    Args:
        account_identifier: The public key or account hash of the account.
    """
    client = get_rest_client()
    result = await client.get(f"/accounts/{account_identifier}")

    if result is None:
        return f"Account not found: {account_identifier}"

    account = safe_get(result, "data", default=result)
    if not account:
        return f"Account not found: {account_identifier}"

    liquid_motes = safe_get(account, "balance")
    staked_motes = safe_get(account, "staked_balance")
    delegated_motes = safe_get(account, "delegated_balance")
    total_motes = sum_motes(liquid_motes, staked_motes, delegated_motes)

    lines = [
        "## Account Balance",
        f"- **Public Key:** {format_hash(safe_get(account, 'public_key'))}",
        f"- **Liquid Balance:** {motes_to_cspr(liquid_motes)}",
        f"- **Staked Balance:** {motes_to_cspr(staked_motes)}",
        f"- **Delegated Balance:** {motes_to_cspr(delegated_motes)}",
        f"- **Total (liquid + staked + delegated):** {motes_to_cspr(total_motes)}",
    ]
    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_account_deploys(
    public_key: str,
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get recent deploys (transactions) for a Casper Network account.

    Args:
        public_key: The public key of the account.
        page:       Page number (default: 1).
        page_size:  Results per page (default: 10, max: 250).
    """
    client = get_rest_client()
    result = await client.get(
        f"/accounts/{public_key}/deploys",
        params={"page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return f"No deploys found for account: {public_key}"

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return f"No deploys found for account: {public_key}"

    lines = [f"## Account Deploys (Page {page}, {item_count} total)"]
    for deploy in data:
        lines.append("---")
        lines.append(f"- **Deploy Hash:** {format_hash(safe_get(deploy, 'deploy_hash'))}")
        lines.append(f"- **Status:** {safe_get(deploy, 'status') or 'N/A'}")
        lines.append(f"- **Cost:** {motes_to_cspr(safe_get(deploy, 'cost'))}")
        lines.append(f"- **Block Height:** {safe_get(deploy, 'block_height') or 'N/A'}")
        lines.append(f"- **Timestamp:** {format_timestamp(safe_get(deploy, 'timestamp'))}")
        error_msg = safe_get(deploy, "error_message")
        if error_msg:
            lines.append(f"- **Error:** {error_msg}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_account_delegations(
    public_key: str,
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get delegation information for a Casper Network account, showing which
    validators the account has delegated to.

    Args:
        public_key: The public key of the account.
        page:       Page number (default: 1).
        page_size:  Results per page (default: 10, max: 250).
    """
    client = get_rest_client()
    result = await client.get(
        f"/accounts/{public_key}/delegations",
        params={"page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return f"No delegations found for account: {public_key}"

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return f"No delegations found for account: {public_key}"

    lines = [f"## Account Delegations (Page {page}, {item_count} total)"]
    for delegation in data:
        lines.append("---")
        lines.append(f"- **Validator:** {format_hash(safe_get(delegation, 'validator_public_key'))}")
        lines.append(f"- **Staked Amount:** {motes_to_cspr(safe_get(delegation, 'stake'))}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_accounts(
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get a paginated list of all accounts on the Casper Network.

    Args:
        page:      Page number (default: 1).
        page_size: Results per page (default: 10, max: 250).
    """
    client = get_rest_client()
    result = await client.get(
        "/accounts",
        params={"page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return "No accounts found."

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return "No accounts found."

    lines = [f"## Accounts (Page {page}, {item_count} total)"]
    for account in data:
        lines.append("---")
        lines.append(f"- **Public Key:** {format_hash(safe_get(account, 'public_key'))}")
        lines.append(f"  Account Hash: {format_hash(safe_get(account, 'account_hash'))}")
        lines.append(f"  Balance: {motes_to_cspr(safe_get(account, 'balance'))}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_account_contract_packages(
    public_key: str,
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get contract packages deployed by a Casper Network account.

    Args:
        public_key: The public key of the account.
        page:       Page number (default: 1).
        page_size:  Results per page (default: 10, max: 250).
    """
    client = get_rest_client()
    result = await client.get(
        f"/accounts/{public_key}/contract-packages",
        params={"page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return f"No contract packages found for account: {public_key}"

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return f"No contract packages found for account: {public_key}"

    lines = [f"## Account Contract Packages (Page {page}, {item_count} total)"]
    for pkg in data:
        lines.append("---")
        lines.append(f"- **Package Hash:** {format_hash(safe_get(pkg, 'contract_package_hash'))}")
        lines.append(f"  Name: {safe_get(pkg, 'name') or 'N/A'}")
        lines.append(f"  Description: {safe_get(pkg, 'description') or 'N/A'}")
        lines.append(f"  Owner: {format_hash(safe_get(pkg, 'owner_public_key'))}")
        lines.append(f"  Created: {format_timestamp(safe_get(pkg, 'timestamp'))}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_account_delegation_rewards(
    public_key: str,
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get per-era delegation rewards for a Casper Network account.

    Args:
        public_key: The public key of the account.
        page:       Page number (default: 1).
        page_size:  Results per page (default: 10, max: 250).
    """
    client = get_rest_client()
    result = await client.get(
        f"/accounts/{public_key}/delegation-rewards",
        params={"page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return f"No delegation rewards found for account: {public_key}"

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return f"No delegation rewards found for account: {public_key}"

    lines = [f"## Account Delegation Rewards (Page {page}, {item_count} total)"]
    for reward in data:
        lines.append("---")
        lines.append(f"- **Era:** {safe_get(reward, 'era_id') or 'N/A'}")
        lines.append(f"  Validator: {format_hash(safe_get(reward, 'validator_public_key'))}")
        lines.append(f"  Amount: {motes_to_cspr(safe_get(reward, 'amount'))}")
        lines.append(f"  Timestamp: {format_timestamp(safe_get(reward, 'timestamp'))}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_total_account_delegation_rewards(public_key: str) -> str:
    """
    Get the cumulative delegation rewards ever earned by a Casper Network account.

    Args:
        public_key: The public key of the account.
    """
    client = get_rest_client()
    result = await client.get(f"/accounts/{public_key}/total-delegation-rewards")

    total_motes = safe_get(result, "data") if result is not None else None

    lines = [
        "## Total Account Delegation Rewards",
        f"- **Public Key:** {format_hash(public_key)}",
        f"- **Total Rewards:** {motes_to_cspr(total_motes)}",
    ]
    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_total_validator_delegator_rewards(public_key: str) -> str:
    """
    Get the total delegation rewards paid out by a validator to all its delegators.

    Args:
        public_key: The public key of the validator.
    """
    client = get_rest_client()
    result = await client.get(f"/validators/{public_key}/total-delegator-rewards")

    total_motes = safe_get(result, "data") if result is not None else None

    lines = [
        "## Total Validator Delegator Rewards",
        f"- **Validator Public Key:** {format_hash(public_key)}",
        f"- **Total Rewards:** {motes_to_cspr(total_motes)}",
    ]
    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_account_undelegations(
    public_key: str,
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get pending undelegations for a Casper Network account.
    Funds are released 7 eras after the era of creation.

    Args:
        public_key: The public key of the account.
        page:       Page number (default: 1).
        page_size:  Results per page (default: 10, max: 250).
    """
    client = get_rest_client()
    result = await client.get(
        f"/accounts/{public_key}/undelegations",
        params={"page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return f"No pending undelegations found for account: {public_key}"

    raw_data = safe_get(result, "data")
    # CSPR.Cloud occasionally returns a list of null-field placeholders when
    # undelegations are empty.  Filter to rows that have at least a validator key.
    if raw_data:
        data = [u for u in raw_data if isinstance(u, dict) and u.get("validator_public_key")]
    else:
        data = []

    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return f"No pending undelegations found for account: {public_key}"

    lines = [f"## Account Undelegations (Page {page}, {item_count} total)"]
    for u in data:
        delegator_type_id = safe_get(u, "delegator_identifier_type_id")
        delegator_type = "Purse" if delegator_type_id == 1 else "Account"
        era_of_creation = safe_get(u, "era_of_creation")
        lines.append("---")
        lines.append(f"- **Validator:** {format_hash(safe_get(u, 'validator_public_key'))}")
        lines.append(f"  Amount: {motes_to_cspr(safe_get(u, 'amount'))}")
        lines.append(
            f"  Era of Creation: {era_of_creation or 'N/A'} (released 7 eras later)"
        )
        lines.append(f"  Delegator Type: {delegator_type}")
        lines.append(f"  Bonding Purse: {format_hash(safe_get(u, 'bonding_purse'))}")
        lines.append(f"  Initiated: {format_timestamp(safe_get(u, 'timestamp'))}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_purse_delegations(
    purse_uref: str,
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get delegations for a specific purse on the Casper Network.

    Args:
        purse_uref: The purse URef (e.g. uref-abc...123-007).
        page:       Page number (default: 1).
        page_size:  Results per page (default: 10, max: 250).
    """
    client = get_rest_client()
    result = await client.get(
        f"/purse-urefs/{purse_uref}/delegations",
        params={"page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return f"No delegations found for purse: {purse_uref}"

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return f"No delegations found for purse: {purse_uref}"

    lines = [f"## Purse Delegations (Page {page}, {item_count} total)"]
    for delegation in data:
        lines.append("---")
        lines.append(f"- **Validator:** {format_hash(safe_get(delegation, 'validator_public_key'))}")
        lines.append(f"- **Staked Amount:** {motes_to_cspr(safe_get(delegation, 'stake'))}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_purse_delegation_rewards(
    purse_uref: str,
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get per-era delegation rewards for a specific purse on the Casper Network.

    Args:
        purse_uref: The purse URef.
        page:       Page number (default: 1).
        page_size:  Results per page (default: 10, max: 250).
    """
    client = get_rest_client()
    result = await client.get(
        f"/purse-urefs/{purse_uref}/delegation-rewards",
        params={"page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return f"No delegation rewards found for purse: {purse_uref}"

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return f"No delegation rewards found for purse: {purse_uref}"

    lines = [f"## Purse Delegation Rewards (Page {page}, {item_count} total)"]
    for reward in data:
        lines.append("---")
        lines.append(f"- **Era:** {safe_get(reward, 'era_id') or 'N/A'}")
        lines.append(f"  Validator: {format_hash(safe_get(reward, 'validator_public_key'))}")
        lines.append(f"  Amount: {motes_to_cspr(safe_get(reward, 'amount'))}")
        lines.append(f"  Timestamp: {format_timestamp(safe_get(reward, 'timestamp'))}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_total_purse_delegation_rewards(purse_uref: str) -> str:
    """
    Get the total delegation rewards for a specific purse on the Casper Network.

    Args:
        purse_uref: The purse URef.
    """
    client = get_rest_client()
    result = await client.get(f"/purse-urefs/{purse_uref}/total-delegation-rewards")

    total_motes = safe_get(result, "data") if result is not None else None

    lines = [
        "## Total Purse Delegation Rewards",
        f"- **Purse:** {format_hash(purse_uref)}",
        f"- **Total Rewards:** {motes_to_cspr(total_motes)}",
    ]
    return "\n".join(lines) + "\n"
