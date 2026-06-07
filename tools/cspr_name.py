"""
tools/cspr_name.py — CSPR.name Tools
======================================
KinetiFi Casper MCP Server — Python Port

Exposes read-only tools to resolve CSPR.name aliases via the
CSPR.Cloud REST API. Ported from C# CsprNameTools.cs.
"""

from __future__ import annotations

from server import mcp
from utils.client import get_rest_client
from utils.formatting import format_bool, format_hash, safe_get


@mcp.tool()
async def resolve_cspr_name(name: str) -> str:
    """
    Resolve a CSPR.name to an account hash on the Casper Network.

    Args:
        name: The CSPR.name to resolve (e.g., 'alice.cspr').
    """
    client = get_rest_client()
    # The standard route for this resolution. Note: may not be available on all testnets.
    result = await client.get(f"/cspr-names/{name}")

    if result is None:
        return f"CSPR.name not found: {name}"

    data = safe_get(result, "data")
    if not data or not isinstance(data, dict):
        if "resolved_hash" in result:
            data = result
        else:
            return f"CSPR.name not found: {name}"

    lines = [
        "## CSPR.name Resolution",
        f"- **Name:** {safe_get(data, 'name', default='N/A')}",
        f"- **Token ID:** {safe_get(data, 'name_token_id', default='N/A')}",
        f"- **Resolved Hash:** {format_hash(safe_get(data, 'resolved_hash'))}",
    ]

    # Handle IsPrimary, checking for None
    is_primary = safe_get(data, "is_primary")
    lines.append(f"- **Is Primary:** {format_bool(is_primary) if is_primary is not None else 'N/A'}")
    lines.append(f"- **Expires At:** {safe_get(data, 'expires_at', default='N/A')}")

    return "\n".join(lines) + "\n"
