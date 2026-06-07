"""
tools/transfer.py — Transfer Tools
==================================
KinetiFi Casper MCP Server — Python Port

Exposes read-only tools to query native CSPR transfers on the Casper Network
via the CSPR.Cloud REST API. Ported from C# TransferTools.cs.
"""

from __future__ import annotations

from server import mcp
from utils.client import get_rest_client
from utils.formatting import format_hash, format_timestamp, motes_to_cspr, safe_get

_PAGE_HARD_MAX = 250


def _page_size(requested: int) -> int:
    return min(max(1, requested), _PAGE_HARD_MAX)


def _pagination_footer(page: int, result: dict) -> str:
    page_count = safe_get(result, "page_count", default="?")
    return f"\nPage {page} of {page_count}"


@mcp.tool()
async def get_transfers(
    account_identifier: str,
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get native CSPR transfer history for a Casper Network account.

    Args:
        account_identifier: The public key or account hash.
    """
    client = get_rest_client()
    result = await client.get(
        f"/accounts/{account_identifier}/transfers",
        params={"page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return f"No transfers found for account: {account_identifier}"

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return f"No transfers found for account: {account_identifier}"

    lines = [f"## Account Transfers (Page {page}, {item_count} total)"]

    for t in data:
        lines.append("---")
        lines.append(f"- **Deploy:** {format_hash(safe_get(t, 'deploy_hash'))}")
        from_acc = safe_get(t, "from_purse_public_key", default=None) or safe_get(t, "initiator_account_hash", default="N/A")
        to_acc = safe_get(t, "to_public_key", default=None) or safe_get(t, "to_account_hash", default="N/A")
        lines.append(f"  From: {format_hash(from_acc)}")
        lines.append(f"  To: {format_hash(to_acc)}")
        lines.append(f"  Amount: {motes_to_cspr(safe_get(t, 'amount'))}")
        block = safe_get(t, "block_height", default="N/A")
        ts = format_timestamp(safe_get(t, "timestamp"))
        lines.append(f"  Block: {block} | {ts}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_deploy_transfers(
    deploy_hash: str,
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get native CSPR transfers for a specific deploy on the Casper Network.
    """
    client = get_rest_client()
    result = await client.get(
        f"/deploys/{deploy_hash}/transfers",
        params={"page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return f"No transfers found for deploy: {deploy_hash}"

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return f"No transfers found for deploy: {deploy_hash}"

    lines = [
        f"## Deploy Transfers (Page {page}, {item_count} total)",
        f"Deploy: {deploy_hash}"
    ]

    for t in data:
        lines.append("---")
        from_acc = safe_get(t, "from_purse_public_key", default=None) or safe_get(t, "initiator_account_hash", default="N/A")
        to_acc = safe_get(t, "to_public_key", default=None) or safe_get(t, "to_account_hash", default="N/A")
        lines.append(f"- From: {format_hash(from_acc)}")
        lines.append(f"  To: {format_hash(to_acc)}")
        lines.append(f"  Amount: {motes_to_cspr(safe_get(t, 'amount'))}")
        block = safe_get(t, "block_height", default="N/A")
        ts = format_timestamp(safe_get(t, "timestamp"))
        lines.append(f"  Block: {block} | {ts}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_purse_transfers(
    purse_uref: str,
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get native CSPR transfers for a specific purse on the Casper Network.
    """
    client = get_rest_client()
    result = await client.get(
        f"/purses/{purse_uref}/transfers",
        params={"page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return f"No transfers found for purse: {purse_uref}"

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return f"No transfers found for purse: {purse_uref}"

    lines = [f"## Purse Transfers (Page {page}, {item_count} total)"]

    for t in data:
        lines.append("---")
        lines.append(f"- **Deploy:** {format_hash(safe_get(t, 'deploy_hash'))}")
        from_acc = safe_get(t, "from_purse_public_key", default=None) or safe_get(t, "initiator_account_hash", default="N/A")
        to_acc = safe_get(t, "to_public_key", default=None) or safe_get(t, "to_account_hash", default="N/A")
        lines.append(f"  From: {format_hash(from_acc)}")
        lines.append(f"  To: {format_hash(to_acc)}")
        lines.append(f"  Amount: {motes_to_cspr(safe_get(t, 'amount'))}")
        block = safe_get(t, "block_height", default="N/A")
        ts = format_timestamp(safe_get(t, "timestamp"))
        lines.append(f"  Block: {block} | {ts}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"
