"""
tools/deploy.py — Deploy (Transaction) Tools
==============================================
KinetiFi Casper MCP Server — Python Port

Exposes read-only tools to query Casper Network deploy/transaction information
via the CSPR.Cloud REST API.  Ported from C# DeployTools.cs.

The `transfers` sub-array inside a deploy response uses snake_case field names:
  from_purse_public_key, to_public_key, amount
"""

from __future__ import annotations

from server import mcp
from utils.client import get_rest_client
from utils.formatting import (
    format_hash,
    format_timestamp,
    motes_to_cspr,
    safe_get,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_PAGE_HARD_MAX = 250


def _page_size(requested: int) -> int:
    return min(max(1, requested), _PAGE_HARD_MAX)


def _pagination_footer(page: int, result: dict) -> str:
    page_count = safe_get(result, "page_count", default="?")
    return f"\nPage {page} of {page_count}"


def _deploy_list_entry(deploy: dict) -> list[str]:
    """Return compact list-view lines for a single deploy."""
    return [
        f"- **Deploy Hash:** {format_hash(safe_get(deploy, 'deploy_hash'))}",
        f"  Caller: {format_hash(safe_get(deploy, 'caller_public_key'))}",
        f"  Status: {safe_get(deploy, 'status') or 'N/A'} | "
        f"Cost: {motes_to_cspr(safe_get(deploy, 'cost'))}",
        f"  Block Height: {safe_get(deploy, 'block_height') or 'N/A'} | "
        f"{format_timestamp(safe_get(deploy, 'timestamp'))}",
    ]


# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------


@mcp.tool()
async def get_deploy(deploy_hash: str) -> str:
    """
    Get detailed information about a specific Casper Network deploy (transaction)
    by its hash, including execution status, cost, gas, and embedded transfers.

    Args:
        deploy_hash: The deploy hash (64-char hex string).
    """
    client = get_rest_client()
    result = await client.get(f"/deploys/{deploy_hash}")

    if result is None:
        return f"Deploy not found: {deploy_hash}"

    deploy = safe_get(result, "data")
    if not deploy or not isinstance(deploy, dict):
        return f"Deploy not found: {deploy_hash}"

    lines = [
        "## Deploy Information",
        f"- **Deploy Hash:** {format_hash(safe_get(deploy, 'deploy_hash'))}",
        f"- **Block Hash:** {format_hash(safe_get(deploy, 'block_hash'))}",
        f"- **Block Height:** {safe_get(deploy, 'block_height') or 'N/A'}",
        f"- **Caller:** {format_hash(safe_get(deploy, 'caller_public_key'))}",
    ]

    caller_hash = deploy.get("caller_hash")
    if caller_hash:
        lines.append(f"- **Caller Hash:** {format_hash(caller_hash)}")

    caller_cspr_name = deploy.get("caller_cspr_name")
    if caller_cspr_name:
        lines.append(f"- **Caller CSPR.name:** {caller_cspr_name}")

    lines += [
        f"- **Status:** {safe_get(deploy, 'status') or 'N/A'}",
        f"- **Cost:** {motes_to_cspr(safe_get(deploy, 'cost'))}",
        f"- **Payment Amount:** {motes_to_cspr(safe_get(deploy, 'payment_amount'))}",
    ]

    consumed_gas = deploy.get("consumed_gas")
    if consumed_gas:
        lines.append(f"- **Consumed Gas:** {motes_to_cspr(consumed_gas)}")

    refund_amount = deploy.get("refund_amount")
    if refund_amount:
        lines.append(f"- **Refund Amount:** {motes_to_cspr(refund_amount)}")

    version_id = deploy.get("version_id")
    if version_id is not None:
        version_label = "Transaction" if version_id == 2 else "Deploy"
        lines.append(f"- **Casper Version:** {version_label} (id={version_id})")

    lines.append(f"- **Timestamp:** {format_timestamp(safe_get(deploy, 'timestamp'))}")

    contract_hash = deploy.get("contract_hash")
    if contract_hash:
        lines.append(f"- **Contract Hash:** {format_hash(contract_hash)}")

    contract_package_hash = deploy.get("contract_package_hash")
    if contract_package_hash:
        lines.append(f"- **Contract Package:** {format_hash(contract_package_hash)}")

    error_message = deploy.get("error_message")
    if error_message:
        lines.append(f"- **Error:** {error_message}")

    # Embedded transfers (native CSPR transfers within this deploy)
    transfers = deploy.get("transfers") or []
    if transfers:
        lines.append("")
        lines.append(f"### Transfers ({len(transfers)})")
        for t in transfers:
            from_pk = format_hash(safe_get(t, "from_purse_public_key"))
            to_pk = format_hash(safe_get(t, "to_public_key"))
            amount = motes_to_cspr(safe_get(t, "amount"))
            lines.append(f"- From: {from_pk} → To: {to_pk} | Amount: {amount}")

    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_deploys(
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get a paginated list of all deploys (transactions) on the Casper Network,
    sorted by timestamp descending.

    Args:
        page:      Page number (default: 1).
        page_size: Results per page (default: 10, max: 250).
    """
    client = get_rest_client()
    result = await client.get(
        "/deploys",
        params={"page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return "No deploys found."

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return "No deploys found."

    lines = [f"## Deploys (Page {page}, {item_count} total)"]
    for deploy in data:
        lines.append("---")
        lines.extend(_deploy_list_entry(deploy))

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_block_deploys(
    block_hash: str,
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get deploys (transactions) included in a specific block on the Casper Network.

    Args:
        block_hash: The block hash (64-char hex string).
        page:       Page number (default: 1).
        page_size:  Results per page (default: 10, max: 250).
    """
    client = get_rest_client()
    result = await client.get(
        f"/blocks/{block_hash}/deploys",
        params={"page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return f"No deploys found for block: {block_hash}"

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return f"No deploys found for block: {block_hash}"

    lines = [
        f"## Block Deploys (Page {page}, {item_count} total)",
        f"Block: {format_hash(block_hash)}",
    ]
    for deploy in data:
        lines.append("---")
        lines.append(f"- **Deploy Hash:** {format_hash(safe_get(deploy, 'deploy_hash'))}")
        lines.append(f"  Caller: {format_hash(safe_get(deploy, 'caller_public_key'))}")
        lines.append(
            f"  Status: {safe_get(deploy, 'status') or 'N/A'} | "
            f"Cost: {motes_to_cspr(safe_get(deploy, 'cost'))}"
        )
        lines.append(f"  Timestamp: {format_timestamp(safe_get(deploy, 'timestamp'))}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_deploy_execution_types() -> str:
    """
    Get the list of deploy execution types on the Casper Network
    (e.g. ModuleBytes, StoredContractByHash, Native, etc.).
    """
    client = get_rest_client()
    result = await client.get("/deploy-execution-types")

    if result is None:
        return "No deploy execution types found."

    data = safe_get(result, "data") or []
    if not data:
        return "No deploy execution types found."

    lines = [f"## Deploy Execution Types ({len(data)} total)"]
    for et in data:
        et_id = safe_get(et, "id", default="N/A")
        et_name = safe_get(et, "name", default="N/A")
        lines.append(f"- **ID:** {et_id} | **Name:** {et_name}")

    return "\n".join(lines) + "\n"
