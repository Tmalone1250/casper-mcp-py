"""
tools/bidder.py — Bidder Tools
==============================
KinetiFi Casper MCP Server — Python Port

Exposes read-only tools to query bidders on the Casper Network via the
CSPR.Cloud REST API. Ported from C# BidderTools.cs.
"""

from __future__ import annotations

import time

from server import mcp
from utils.client import get_rest_client
from utils.config import get_config
from utils.formatting import format_bool, format_hash, motes_to_cspr, safe_get

_PAGE_HARD_MAX = 250

_era_cache: dict[str, tuple[str, float]] = {}
_ERA_TTL = 60.0


def _page_size(requested: int) -> int:
    return min(max(1, requested), _PAGE_HARD_MAX)


def _pagination_footer(page: int, result: dict) -> str:
    page_count = safe_get(result, "page_count", default="?")
    return f"\nPage {page} of {page_count}"


async def _resolve_current_era() -> str | None:
    client = get_rest_client()
    net = get_config().network
    now = time.time()
    
    if net in _era_cache:
        era, fetched_at = _era_cache[net]
        if now - fetched_at < _ERA_TTL:
            return era

    # Attempt to fetch auction metrics
    for path in ["/auction-metrics", "/auction"]:
        result = await client.get(path)
        if result is not None:
            data = safe_get(result, "data")
            if isinstance(data, dict):
                era = safe_get(data, "current_era_id", default=None)
                if era:
                    _era_cache[net] = (str(era), now)
                    return str(era)

    return None


@mcp.tool()
async def get_bidder(
    public_key: str,
    era_id: str | None = None,
) -> str:
    """
    Get information about a specific bidder on the Casper Network by public key.

    Args:
        public_key: The public key of the bidder.
        era_id:     Era ID (defaults to the current era).
    """
    client = get_rest_client()
    resolved_era = era_id if era_id else await _resolve_current_era()
    
    if not resolved_era:
        return "Unable to determine current era. Cannot fetch bidder."

    result = await client.get(
        f"/bidders/{public_key}",
        params={"era_id": resolved_era},
    )

    if result is None:
        return f"Bidder not found: {public_key}"

    bidder = safe_get(result, "data")
    if not bidder or not isinstance(bidder, dict):
        if "public_key" in result:
            bidder = result
        else:
            return f"Bidder not found: {public_key}"

    lines = [
        "## Bidder Information",
        f"- **Public Key:** {format_hash(safe_get(bidder, 'public_key'))}",
        f"- **Rank:** #{safe_get(bidder, 'rank', default='N/A')}",
        f"- **Active:** {format_bool(safe_get(bidder, 'is_active'))}",
        f"- **Fee:** {safe_get(bidder, 'fee', default='N/A')}%",
        f"- **Self Stake:** {motes_to_cspr(safe_get(bidder, 'self_stake'))}",
        f"- **Total Stake:** {motes_to_cspr(safe_get(bidder, 'total_stake'))}",
        f"- **Self Share:** {safe_get(bidder, 'self_share', default='N/A')}",
        f"- **Network Share:** {safe_get(bidder, 'network_share', default='N/A')}",
    ]

    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_bidders(
    era_id: str | None = None,
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get a list of bidders on the Casper Network.

    Args:
        era_id: Era ID (defaults to the current era).
    """
    client = get_rest_client()
    resolved_era = era_id if era_id else await _resolve_current_era()
    
    if not resolved_era:
        return "Unable to determine current era. Cannot fetch bidders."

    result = await client.get(
        "/bidders",
        params={"era_id": resolved_era, "page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return "No bidders found."

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return "No bidders found."

    lines = [f"## Bidders (Page {page}, {item_count} total)"]

    for b in data:
        lines.append("---")
        rank = safe_get(b, "rank", default="N/A")
        is_active = format_bool(safe_get(b, "is_active"))
        lines.append(f"- **Rank #{rank}** | **Active:** {is_active}")
        lines.append(f"  Public Key: {format_hash(safe_get(b, 'public_key'))}")
        fee = safe_get(b, "fee", default="N/A")
        self_stake = motes_to_cspr(safe_get(b, "self_stake"))
        lines.append(f"  Fee: {fee}% | Self Stake: {self_stake}")
        total_stake = motes_to_cspr(safe_get(b, "total_stake"))
        net_share = safe_get(b, "network_share", default="N/A")
        lines.append(f"  Total Stake: {total_stake} | Network Share: {net_share}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"
