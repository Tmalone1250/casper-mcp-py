"""
tools/centralized_account.py — Centralized Account Tools
========================================================
KinetiFi Casper MCP Server — Python Port

Exposes read-only tools to query centralized account mappings on the Casper Network
via the CSPR.Cloud REST API. Ported from C# CentralizedAccountTools.cs.
"""

from __future__ import annotations

from server import mcp
from utils.client import get_rest_client
from utils.formatting import format_hash, safe_get

_PAGE_HARD_MAX = 250


def _page_size(requested: int) -> int:
    return min(max(1, requested), _PAGE_HARD_MAX)


def _pagination_footer(page: int, result: dict) -> str:
    page_count = safe_get(result, "page_count", default="?")
    return f"\nPage {page} of {page_count}"


@mcp.tool()
async def get_centralized_account_info(
    account_hash: str,
) -> str:
    """
    Get centralized account information for a Casper Network account by account hash.
    """
    client = get_rest_client()
    result = await client.get(f"/centralized-accounts/{account_hash}")

    if result is None:
        return f"Centralized account info not found: {account_hash}"

    info = safe_get(result, "data")
    if not info or not isinstance(info, dict):
        if "account_hash" in result:
            info = result
        else:
            return f"Centralized account info not found: {account_hash}"

    lines = [
        "## Centralized Account Information",
        f"- **Account Hash:** {format_hash(safe_get(info, 'account_hash'))}",
        f"- **Name:** {safe_get(info, 'name', default='N/A')}",
        f"- **URL:** {safe_get(info, 'url', default='N/A')}",
        f"- **Avatar URL:** {safe_get(info, 'avatar_url', default='N/A')}",
    ]

    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_centralized_accounts(
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get a list of centralized account information entries on the Casper Network.
    """
    client = get_rest_client()
    result = await client.get(
        "/centralized-accounts",
        params={"page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return "No centralized accounts found."

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return "No centralized accounts found."

    lines = [f"## Centralized Accounts (Page {page}, {item_count} total)"]

    for info in data:
        lines.append("---")
        name = safe_get(info, "name", default="N/A")
        lines.append(f"- **Name:** {name}")
        ahash = format_hash(safe_get(info, "account_hash"))
        lines.append(f"  Account Hash: {ahash}")
        url = safe_get(info, "url", default="N/A")
        lines.append(f"  URL: {url}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"
