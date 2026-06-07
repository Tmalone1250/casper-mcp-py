"""
tools/block.py — Block Tools
==============================
KinetiFi Casper MCP Server — Python Port

Exposes read-only tools to query Casper Network block information via the
CSPR.Cloud REST API.  Ported from C# BlockTools.cs.
"""

from __future__ import annotations

from server import mcp
from utils.client import get_rest_client
from utils.formatting import (
    format_bool,
    format_hash,
    format_number,
    format_timestamp,
    safe_get,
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


def _block_summary_line(block: dict) -> tuple[str, str]:
    """
    Return the two compact summary lines used in list views.

    Returns:
        (headline, detail) — two markdown bullet strings.
    """
    height = safe_get(block, "block_height", default="N/A")
    bhash = format_hash(safe_get(block, "block_hash"))
    era = safe_get(block, "era_id", default="N/A")
    transfers = safe_get(block, "native_transfers_number", default=0) or 0
    calls = safe_get(block, "contract_calls_number", default=0) or 0
    ts = format_timestamp(safe_get(block, "timestamp"))
    headline = f"- **Height:** {height} | **Hash:** {bhash}"
    detail = f"  Era: {era} | Transfers: {transfers} | Calls: {calls} | {ts}"
    return headline, detail


# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------


@mcp.tool()
async def get_block(block_hash: str) -> str:
    """
    Get detailed information about a specific Casper Network block by its hash.

    Args:
        block_hash: The block hash (64-char hex string).
    """
    client = get_rest_client()
    result = await client.get(f"/blocks/{block_hash}")

    if result is None:
        return f"Block not found: {block_hash}"

    block = safe_get(result, "data", default=result)
    if not block or not isinstance(block, dict):
        return f"Block not found: {block_hash}"

    lines = [
        "## Block Information",
        f"- **Block Height:** {safe_get(block, 'block_height', default='N/A')}",
        f"- **Block Hash:** {format_hash(safe_get(block, 'block_hash'))}",
        f"- **Parent Hash:** {format_hash(safe_get(block, 'parent_block_hash'))}",
        f"- **State Root Hash:** {format_hash(safe_get(block, 'state_root_hash'))}",
        f"- **Era ID:** {safe_get(block, 'era_id', default='N/A')}",
        f"- **Proposer:** {format_hash(safe_get(block, 'proposer_public_key'))}",
        f"- **Native Transfers:** {safe_get(block, 'native_transfers_number', default=0) or 0}",
        f"- **Contract Calls:** {safe_get(block, 'contract_calls_number', default=0) or 0}",
        f"- **Switch Block:** {format_bool(safe_get(block, 'is_switch_block'))}",
        f"- **Timestamp:** {format_timestamp(safe_get(block, 'timestamp'))}",
    ]
    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_latest_blocks(
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get the latest blocks from the Casper Network, sorted by height descending.

    Args:
        page:      Page number (default: 1).
        page_size: Results per page (default: 10, max: 250).
    """
    client = get_rest_client()
    result = await client.get(
        "/blocks",
        params={"page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return "No blocks found."

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return "No blocks found."

    lines = [f"## Latest Blocks (Page {page}, {item_count} total)"]
    for block in data:
        lines.append("---")
        headline, detail = _block_summary_line(block)
        lines.append(headline)
        lines.append(detail)

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_validator_blocks(
    public_key: str,
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get blocks proposed by a specific validator on the Casper Network.

    Args:
        public_key: The validator's public key.
        page:       Page number (default: 1).
        page_size:  Results per page (default: 10, max: 250).
    """
    client = get_rest_client()
    result = await client.get(
        f"/validators/{public_key}/blocks",
        params={"page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return f"No blocks found for validator: {public_key}"

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return f"No blocks found for validator: {public_key}"

    lines = [f"## Validator Blocks (Page {page}, {item_count} total)"]
    for block in data:
        lines.append("---")
        headline, detail = _block_summary_line(block)
        lines.append(headline)
        lines.append(detail)

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"
