"""
tools/contract.py — Contract Tools
====================================
KinetiFi Casper MCP Server — Python Port

Exposes read-only tools to query Casper Network smart contracts via the
CSPR.Cloud REST API. Ported from C# ContractTools.cs.
"""

from __future__ import annotations

from server import mcp
from utils.client import get_rest_client
from utils.formatting import (
    format_bool,
    format_decimal,
    format_hash,
    format_timestamp,
    safe_get,
)

_PAGE_HARD_MAX = 250


def _page_size(requested: int) -> int:
    return min(max(1, requested), _PAGE_HARD_MAX)


def _pagination_footer(page: int, result: dict) -> str:
    page_count = safe_get(result, "page_count", default="?")
    return f"\nPage {page} of {page_count}"


@mcp.tool()
async def get_contract(contract_hash: str) -> str:
    """
    Get information about a Casper Network smart contract by its hash.

    Args:
        contract_hash: The contract hash.
    """
    client = get_rest_client()
    result = await client.get(f"/contracts/{contract_hash}")

    if result is None:
        return f"Contract not found: {contract_hash}"

    # Sometimes the API wraps a single object in 'data', sometimes not.
    # CSPR.cloud /contracts/{hash} typically wraps in {"data": {...}}
    contract = safe_get(result, "data")
    if not contract or not isinstance(contract, dict):
        # Fallback in case there is no "data" wrapper
        if "contract_hash" in result:
            contract = result
        else:
            return f"Contract not found: {contract_hash}"

    lines = [
        "## Contract Information",
        f"- **Contract Hash:** {format_hash(safe_get(contract, 'contract_hash'))}",
        f"- **Package Hash:** {format_hash(safe_get(contract, 'contract_package_hash'))}",
        f"- **Deploy Hash:** {format_hash(safe_get(contract, 'deploy_hash'))}",
        f"- **Block Height:** {safe_get(contract, 'block_height', default='N/A')}",
        f"- **Contract Type ID:** {safe_get(contract, 'contract_type_id', default='N/A')}",
        f"- **Version:** {safe_get(contract, 'contract_version', default='N/A')}",
        f"- **Disabled:** {format_bool(safe_get(contract, 'is_disabled'))}",
        f"- **Timestamp:** {format_timestamp(safe_get(contract, 'timestamp'))}",
    ]

    pkg = safe_get(contract, "contract_package")
    if pkg and isinstance(pkg, dict):
        lines.append("")
        lines.append("### Contract Package")
        lines.append(f"- **Name:** {safe_get(pkg, 'name', default='N/A')}")
        lines.append(f"- **Description:** {safe_get(pkg, 'description', default='N/A')}")
        lines.append(f"- **Owner:** {format_hash(safe_get(pkg, 'owner_public_key'))}")

    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_contract_entry_points(contract_hash: str) -> str:
    """
    Get the entry points (callable functions) of a Casper Network smart contract.

    Args:
        contract_hash: The contract hash.
    """
    client = get_rest_client()
    result = await client.get(f"/contracts/{contract_hash}/entry-points")

    if result is None:
        return f"No entry points found for contract: {contract_hash}"

    data = safe_get(result, "data") or []
    if not data:
        return f"No entry points found for contract: {contract_hash}"

    item_count = safe_get(result, "item_count", default=len(data))
    lines = [
        f"## Contract Entry Points ({item_count} total)",
        f"Contract: {contract_hash}",
        "",
    ]

    for ep in data:
        name = safe_get(ep, "name", default="unnamed")
        ep_id = safe_get(ep, "id", default="N/A")
        lines.append(f"- **{name}** (ID: {ep_id})")

    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_contracts(
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get a paginated list of all contracts on the Casper Network.

    Args:
        page:      Page number (default: 1).
        page_size: Number of results per page (default: 10, max: 250).
    """
    client = get_rest_client()
    result = await client.get(
        "/contracts",
        params={"page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return "No contracts found."

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return "No contracts found."

    lines = [f"## Contracts (Page {page}, {item_count} total)"]
    for contract in data:
        lines.append("---")
        lines.append(f"- **Contract Hash:** {format_hash(safe_get(contract, 'contract_hash'))}")
        lines.append(f"  Package: {format_hash(safe_get(contract, 'contract_package_hash'))}")
        version = safe_get(contract, "contract_version", default="N/A")
        disabled = format_bool(safe_get(contract, "is_disabled"))
        lines.append(f"  Version: {version} | Disabled: {disabled}")
        lines.append(f"  Timestamp: {format_timestamp(safe_get(contract, 'timestamp'))}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_contract_types() -> str:
    """
    Get the list of contract types on the Casper Network.
    """
    client = get_rest_client()
    result = await client.get("/contract-types")

    if result is None:
        return "No contract types found."

    # Could be a direct list or wrapped in {"data": [...]}
    data = safe_get(result, "data") if isinstance(result, dict) else result
    if not data or not isinstance(data, list):
        return "No contract types found."

    lines = [f"## Contract Types ({len(data)} total)"]
    for ct in data:
        ct_id = safe_get(ct, "id", default="N/A")
        name = safe_get(ct, "name", default="N/A")
        lines.append(f"- **ID:** {ct_id} | **Name:** {name}")

    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_contract_entry_point_costs(
    contract_hash: str,
    entry_point_name: str,
) -> str:
    """
    Get cost statistics for a specific contract entry point on the Casper Network.

    Args:
        contract_hash:    The contract hash.
        entry_point_name: The entry point name.
    """
    client = get_rest_client()
    result = await client.get(
        f"/contracts/{contract_hash}/entry-points/{entry_point_name}/costs"
    )

    if result is None:
        return f"No cost data found for entry point '{entry_point_name}' on contract: {contract_hash}"

    cost = safe_get(result, "data")
    if not cost or not isinstance(cost, dict):
        if "deploys_num" in result:
            cost = result
        else:
            return f"No cost data found for entry point '{entry_point_name}' on contract: {contract_hash}"

    lines = [
        "## Entry Point Cost Statistics",
        f"- **Contract:** {contract_hash}",
        f"- **Entry Point:** {entry_point_name}",
        f"- **Deploys:** {safe_get(cost, 'deploys_num', default='N/A')}",
        f"- **Since:** {format_timestamp(safe_get(cost, 'since'))}",
        f"- **Average Cost:** {format_decimal(safe_get(cost, 'avg_cost'))}",
        f"- **Min Cost:** {format_decimal(safe_get(cost, 'min_cost'))}",
        f"- **Max Cost:** {format_decimal(safe_get(cost, 'max_cost'))}",
        f"- **Average Payment:** {format_decimal(safe_get(cost, 'avg_payment_amount'))}",
        f"- **Min Payment:** {format_decimal(safe_get(cost, 'min_payment_amount'))}",
        f"- **Max Payment:** {format_decimal(safe_get(cost, 'max_payment_amount'))}",
    ]
    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_contract_packages(
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get a paginated list of contract packages on the Casper Network.

    Args:
        page:      Page number (default: 1).
        page_size: Number of results per page (default: 10, max: 250).
    """
    client = get_rest_client()
    result = await client.get(
        "/contract-packages",
        params={"page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return "No contract packages found."

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return "No contract packages found."

    lines = [f"## Contract Packages (Page {page}, {item_count} total)"]
    for pkg in data:
        lines.append("---")
        lines.append(f"- **Package Hash:** {format_hash(safe_get(pkg, 'contract_package_hash'))}")
        name = safe_get(pkg, "name", default="N/A")
        owner = format_hash(safe_get(pkg, "owner_public_key"))
        lines.append(f"  Name: {name} | Owner: {owner}")
        lines.append(f"  Created: {format_timestamp(safe_get(pkg, 'timestamp'))}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_contracts_by_contract_package(
    contract_package_hash: str,
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get contracts belonging to a specific contract package on the Casper Network.

    Args:
        contract_package_hash: The contract package hash.
        page:                  Page number (default: 1).
        page_size:             Number of results per page (default: 10, max: 250).
    """
    client = get_rest_client()
    result = await client.get(
        f"/contract-packages/{contract_package_hash}/contracts",
        params={"page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return f"No contracts found for package: {contract_package_hash}"

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return f"No contracts found for package: {contract_package_hash}"

    lines = [
        f"## Contracts by Package (Page {page}, {item_count} total)",
        f"Package: {contract_package_hash}",
    ]

    for contract in data:
        lines.append("---")
        lines.append(f"- **Contract Hash:** {format_hash(safe_get(contract, 'contract_hash'))}")
        version = safe_get(contract, "contract_version", default="N/A")
        disabled = format_bool(safe_get(contract, "is_disabled"))
        lines.append(f"  Version: {version} | Disabled: {disabled}")
        height = safe_get(contract, "block_height", default="N/A")
        ts = format_timestamp(safe_get(contract, "timestamp"))
        lines.append(f"  Block Height: {height} | Timestamp: {ts}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"
