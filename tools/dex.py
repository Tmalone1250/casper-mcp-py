"""
tools/dex.py — Decentralized Exchange (DEX) Tools
=================================================
KinetiFi Casper MCP Server — Python Port

Exposes read-only tools to query DEX data on the Casper Network via the
CSPR.Cloud REST API. Ported from C# DexTools.cs.
"""

from __future__ import annotations

from server import mcp
from utils.client import get_rest_client
from utils.formatting import format_hash, safe_get

import json
from functools import wraps

_PAGE_HARD_MAX = 250

def handle_network_errors(func):
    @wraps(func)
    async def wrapper(*args, **kwargs):
        try:
            return await func(*args, **kwargs)
        except Exception:
            return json.dumps([{"error": "Service Unavailable: Network timeout or failure."}])
    return wrapper


def _page_size(requested: int) -> int:
    return min(max(1, requested), _PAGE_HARD_MAX)


def _pagination_footer(page: int, result: dict) -> str:
    page_count = safe_get(result, "page_count", default="?")
    return f"\nPage {page} of {page_count}"


@mcp.tool()
@handle_network_errors
async def get_dexes() -> str:
    """
    Get a list of all decentralized exchanges (DEXes) on the Casper Network.
    """
    client = get_rest_client()
    result = await client.get("/dexes")

    if result is None:
        return "No DEXes found."

    data = safe_get(result, "data") if isinstance(result, dict) else result
    if not data or not isinstance(data, list):
        return "No DEXes found."

    lines = ["## Decentralized Exchanges"]
    for dex in data:
        dex_id = safe_get(dex, "id", default=None) or safe_get(dex, "ID", default="N/A")
        name = safe_get(dex, "name", default=None) or safe_get(dex, "Name", default="N/A")
        lines.append(f"- **ID:** {dex_id} | **Name:** {name}")

    return "\n".join(lines) + "\n"


@mcp.tool()
@handle_network_errors
async def get_swaps(
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get a paginated list of token swaps on the Casper Network DEXes.
    """
    client = get_rest_client()
    result = await client.get(
        "/swaps",
        params={"page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return "No swaps found."

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return "No swaps found."

    lines = [f"## Token Swaps (Page {page}, {item_count} total)"]

    for swap in data:
        lines.append("---")
        lines.append(f"- **Transaction:** {format_hash(safe_get(swap, 'transaction_hash'))}")
        sender = safe_get(swap, "sender_public_key", default=None) or safe_get(swap, "sender_hash", default="N/A")
        lines.append(f"  Sender: {format_hash(sender)}")
        t0 = format_hash(safe_get(swap, "token0_contract_package_hash"))
        t1 = format_hash(safe_get(swap, "token1_contract_package_hash"))
        lines.append(f"  Token0: {t0} | Token1: {t1}")
        a0in = safe_get(swap, "amount0_in", default="0")
        a1in = safe_get(swap, "amount1_in", default="0")
        lines.append(f"  Amount0 In: {a0in} | Amount1 In: {a1in}")
        a0out = safe_get(swap, "amount0_out", default="0")
        a1out = safe_get(swap, "amount1_out", default="0")
        lines.append(f"  Amount0 Out: {a0out} | Amount1 Out: {a1out}")
        dex_id = safe_get(swap, "dex_id", default="N/A")
        block = safe_get(swap, "block_height", default="N/A")
        lines.append(f"  DEX ID: {dex_id} | Block: {block}")
        lines.append(f"  Timestamp: {safe_get(swap, 'timestamp', default='N/A')}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"
