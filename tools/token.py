"""
tools/token.py — Fungible Token (CEP-18) Tools
==============================================
KinetiFi Casper MCP Server — Python Port

Exposes read-only tools to query fungible tokens via the CSPR.Cloud REST API.
Ported from C# TokenTools.cs.
"""

from __future__ import annotations

from server import mcp
from utils.client import get_rest_client
from utils.formatting import format_hash, format_timestamp, safe_get

_PAGE_HARD_MAX = 250


def _page_size(requested: int) -> int:
    return min(max(1, requested), _PAGE_HARD_MAX)


def _pagination_footer(page: int, result: dict) -> str:
    page_count = safe_get(result, "page_count", default="?")
    return f"\nPage {page} of {page_count}"


@mcp.tool()
async def get_ft_token_info(contract_package_hash: str) -> str:
    """
    Get information about a fungible token (CEP-18) contract package on the Casper Network.

    Args:
        contract_package_hash: The contract package hash of the fungible token.
    """
    client = get_rest_client()
    result = await client.get(f"/contract-packages/{contract_package_hash}")

    if result is None:
        return f"Token contract package not found: {contract_package_hash}"

    pkg = safe_get(result, "data")
    if not pkg or not isinstance(pkg, dict):
        if "contract_package_hash" in result:
            pkg = result
        else:
            return f"Token contract package not found: {contract_package_hash}"

    lines = [
        "## Fungible Token Information",
        f"- **Contract Package:** {format_hash(safe_get(pkg, 'contract_package_hash'))}",
        f"- **Name:** {safe_get(pkg, 'name', default='N/A')}",
        f"- **Description:** {safe_get(pkg, 'description', default='N/A')}",
        f"- **Owner:** {format_hash(safe_get(pkg, 'owner_public_key'))}",
    ]

    icon = safe_get(pkg, "icon_url")
    if icon:
        lines.append(f"- **Icon URL:** {icon}")

    website = safe_get(pkg, "website_url")
    if website:
        lines.append(f"- **Website URL:** {website}")

    lines.append(f"- **Deploys:** {safe_get(pkg, 'deploys_number', default='N/A')}")
    lines.append(f"- **Created:** {format_timestamp(safe_get(pkg, 'timestamp'))}")

    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_ft_token_holders(
    contract_package_hash: str,
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get the holders (ownership list) of a fungible token on the Casper Network.
    """
    client = get_rest_client()
    result = await client.get(
        f"/contract-packages/{contract_package_hash}/ft-ownership",
        params={"page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return f"No holders found for token: {contract_package_hash}"

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return f"No holders found for token: {contract_package_hash}"

    lines = [f"## Token Holders (Page {page}, {item_count} total)"]
    for holder in data:
        lines.append("---")
        lines.append(f"- **Owner:** {format_hash(safe_get(holder, 'owner_hash'))}")
        lines.append(f"  Balance: {safe_get(holder, 'balance', default='N/A')}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_account_ft_balances(
    account_identifier: str,
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get fungible token balances for a Casper Network account.
    """
    client = get_rest_client()
    result = await client.get(
        f"/accounts/{account_identifier}/ft-ownership",
        params={"page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return f"No fungible token balances found for account: {account_identifier}"

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return f"No fungible token balances found for account: {account_identifier}"

    lines = [f"## Account Fungible Token Balances (Page {page}, {item_count} total)"]
    for token in data:
        lines.append("---")
        lines.append(f"- **Token:** {format_hash(safe_get(token, 'contract_package_hash'))}")
        pkg = safe_get(token, "contract_package")
        if pkg and isinstance(pkg, dict):
            lines.append(f"  Name: {safe_get(pkg, 'name', default='N/A')}")
        lines.append(f"  Balance: {safe_get(token, 'balance', default='N/A')}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_fungible_token_actions(
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get fungible token actions (transfers, mints, burns) on the Casper Network.
    """
    client = get_rest_client()
    result = await client.get(
        "/ft-actions",
        params={"page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return "No fungible token actions found."

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return "No fungible token actions found."

    lines = [f"## Fungible Token Actions (Page {page}, {item_count} total)"]
    for action in data:
        lines.append("---")
        lines.append(f"- **Deploy:** {format_hash(safe_get(action, 'deploy_hash'))}")
        lines.append(f"  Token: {format_hash(safe_get(action, 'contract_package_hash'))}")
        from_acc = safe_get(action, "from_public_key", default=None) or safe_get(action, "from_hash")
        to_acc = safe_get(action, "to_public_key", default=None) or safe_get(action, "to_hash")
        lines.append(f"  From: {format_hash(from_acc)}")
        lines.append(f"  To: {format_hash(to_acc)}")
        amount = safe_get(action, "amount", default="N/A")
        ts = format_timestamp(safe_get(action, "timestamp"))
        lines.append(f"  Amount: {amount} | {ts}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_account_fungible_token_actions(
    account_identifier: str,
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get fungible token actions for a specific account on the Casper Network.
    """
    client = get_rest_client()
    result = await client.get(
        f"/accounts/{account_identifier}/ft-actions",
        params={"page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return f"No fungible token actions found for account: {account_identifier}"

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return f"No fungible token actions found for account: {account_identifier}"

    lines = [f"## Account Fungible Token Actions (Page {page}, {item_count} total)"]
    for action in data:
        lines.append("---")
        lines.append(f"- **Deploy:** {format_hash(safe_get(action, 'deploy_hash'))}")
        lines.append(f"  Token: {format_hash(safe_get(action, 'contract_package_hash'))}")
        from_acc = safe_get(action, "from_public_key", default=None) or safe_get(action, "from_hash")
        to_acc = safe_get(action, "to_public_key", default=None) or safe_get(action, "to_hash")
        lines.append(f"  From: {format_hash(from_acc)}")
        lines.append(f"  To: {format_hash(to_acc)}")
        amount = safe_get(action, "amount", default="N/A")
        ts = format_timestamp(safe_get(action, "timestamp"))
        lines.append(f"  Amount: {amount} | {ts}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_contract_package_fungible_token_actions(
    contract_package_hash: str,
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get fungible token actions for a specific contract package on the Casper Network.
    """
    client = get_rest_client()
    result = await client.get(
        f"/contract-packages/{contract_package_hash}/ft-actions",
        params={"page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return f"No fungible token actions found for contract package: {contract_package_hash}"

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return f"No fungible token actions found for contract package: {contract_package_hash}"

    lines = [f"## Contract Package FT Actions (Page {page}, {item_count} total)"]
    for action in data:
        lines.append("---")
        lines.append(f"- **Deploy:** {format_hash(safe_get(action, 'deploy_hash'))}")
        from_acc = safe_get(action, "from_public_key", default=None) or safe_get(action, "from_hash")
        to_acc = safe_get(action, "to_public_key", default=None) or safe_get(action, "to_hash")
        lines.append(f"  From: {format_hash(from_acc)}")
        lines.append(f"  To: {format_hash(to_acc)}")
        amount = safe_get(action, "amount", default="N/A")
        ts = format_timestamp(safe_get(action, "timestamp"))
        lines.append(f"  Amount: {amount} | {ts}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_ft_action_types() -> str:
    """
    Get the list of fungible token action types on the Casper Network.
    """
    client = get_rest_client()
    result = await client.get("/ft-action-types")

    if result is None:
        return "No FT action types found."

    data = safe_get(result, "data") if isinstance(result, dict) else result
    if not data or not isinstance(data, list):
        return "No FT action types found."

    lines = ["## Fungible Token Action Types"]
    for at in data:
        at_id = safe_get(at, "id", default="N/A")
        name = safe_get(at, "name", default="N/A")
        lines.append(f"- **ID:** {at_id} | **Name:** {name}")

    return "\n".join(lines) + "\n"
