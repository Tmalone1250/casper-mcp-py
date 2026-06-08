"""
tools/validator.py — Validator Tools
======================================
KinetiFi Casper MCP Server — Python Port

Exposes read-only tools to query Casper Network validator information via the
CSPR.Cloud REST API.  Ported from C# ValidatorTools.cs.
"""

from __future__ import annotations

from server import mcp
from utils.client import get_rest_client
from utils.formatting import (
    format_bool,
    format_hash,
    format_number,
    format_timestamp,
    motes_to_cspr,
    safe_get,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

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


async def _get_current_era_id() -> str | None:
    """Fetch the current era ID from auction-metrics."""
    client = get_rest_client()
    result = await client.get("/auction-metrics")
    if result:
        data = safe_get(result, "data") or {}
        era_id = data.get("current_era_id")
        if era_id is not None:
            return str(era_id)
    return None


def _format_percentage(val) -> str:
    if val is None:
        return "N/A"
    try:
        return f"{float(val):.2f}%"
    except (ValueError, TypeError):
        return str(val) + "%"


def _format_double(val) -> str:
    if val is None:
        return "N/A"
    try:
        return f"{float(val):.4f}"
    except (ValueError, TypeError):
        return str(val)


# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------


@mcp.tool()
@handle_network_errors
async def get_validators(
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get a list of validators on the Casper Network with their stake, fee, and performance info.

    Args:
        page:      Page number (default: 1).
        page_size: Results per page (default: 10, max: 250).
    """
    current_era = await _get_current_era_id()
    if not current_era:
        return "Unable to determine current era. Cannot fetch validators."

    client = get_rest_client()
    result = await client.get(
        "/validators",
        params={
            "era_id": current_era,
            "page": page,
            "page_size": _page_size(page_size),
        },
    )

    if result is None:
        return "No validators found."

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return "No validators found."

    lines = [f"## Validators (Page {page}, {item_count} total)"]
    for v in data:
        lines.append("---")
        rank = safe_get(v, "rank", default="N/A")
        active = format_bool(safe_get(v, "is_active"))
        lines.append(f"- **Rank #{rank}** | **Active:** {active}")
        lines.append(f"  Public Key: {format_hash(safe_get(v, 'public_key'))}")
        fee = _format_percentage(safe_get(v, "fee"))
        delegators = format_number(safe_get(v, "delegators_number", default=0))
        lines.append(f"  Fee: {fee} | Delegators: {delegators}")
        self_stake = motes_to_cspr(safe_get(v, "self_stake"))
        del_stake = motes_to_cspr(safe_get(v, "delegators_stake"))
        lines.append(f"  Self Stake: {self_stake} | Delegators Stake: {del_stake}")
        lines.append(f"  Total Stake: {motes_to_cspr(safe_get(v, 'total_stake'))}")
        lines.append(f"  Network Share: {_format_percentage(safe_get(v, 'network_share'))}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"


@mcp.tool()
@handle_network_errors
async def get_validator_info(public_key: str) -> str:
    """
    Get detailed information about a specific Casper Network validator by public key.

    Args:
        public_key: The validator's public key.
    """
    current_era = await _get_current_era_id()
    if not current_era:
        return "Unable to determine current era. Cannot fetch validator info."

    client = get_rest_client()
    result = await client.get(
        f"/validators/{public_key}",
        params={"era_id": current_era},
    )

    if result is None:
        return f"Validator not found: {public_key}"

    v = safe_get(result, "data")
    if not v or not isinstance(v, dict):
        return f"Validator not found: {public_key}"

    lines = [
        "## Validator Information",
        f"- **Rank:** #{safe_get(v, 'rank', default='N/A')}",
        f"- **Public Key:** {format_hash(safe_get(v, 'public_key'))}",
        f"- **Active:** {format_bool(safe_get(v, 'is_active'))}",
        f"- **Era ID:** {safe_get(v, 'era_id', default='N/A')}",
        f"- **Fee:** {_format_percentage(safe_get(v, 'fee'))}",
        f"- **Delegators:** {format_number(safe_get(v, 'delegators_number', default=0))}",
        f"- **Self Stake:** {motes_to_cspr(safe_get(v, 'self_stake'))}",
        f"- **Delegators Stake:** {motes_to_cspr(safe_get(v, 'delegators_stake'))}",
        f"- **Total Stake:** {motes_to_cspr(safe_get(v, 'total_stake'))}",
        f"- **Self Share:** {_format_percentage(safe_get(v, 'self_share'))}",
        f"- **Network Share:** {_format_percentage(safe_get(v, 'network_share'))}",
    ]
    return "\n".join(lines) + "\n"


@mcp.tool()
@handle_network_errors
async def get_validator_delegations(
    public_key: str,
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get delegations to a specific validator on the Casper Network.

    Args:
        public_key: The public key of the validator.
        page:       Page number (default: 1).
        page_size:  Results per page (default: 10, max: 250).
    """
    client = get_rest_client()
    result = await client.get(
        f"/validators/{public_key}/delegations",
        params={"page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return f"No delegations found for validator: {public_key}"

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return f"No delegations found for validator: {public_key}"

    lines = [f"## Validator Delegations (Page {page}, {item_count} total)"]
    for d in data:
        lines.append("---")
        # In the API response the delegator key might be 'delegator_identifier' or 'public_key'
        delegator_pk = d.get("delegator_identifier") or d.get("public_key")
        lines.append(f"- **Delegator:** {format_hash(delegator_pk)}")
        lines.append(f"  Staked Amount: {motes_to_cspr(safe_get(d, 'stake'))}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"


@mcp.tool()
@handle_network_errors
async def get_validator_rewards(
    public_key: str,
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get rewards earned by a specific validator on the Casper Network.

    Args:
        public_key: The public key of the validator.
        page:       Page number (default: 1).
        page_size:  Results per page (default: 10, max: 250).
    """
    client = get_rest_client()
    result = await client.get(
        f"/validators/{public_key}/rewards",
        params={"page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return f"No rewards found for validator: {public_key}"

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return f"No rewards found for validator: {public_key}"

    lines = [f"## Validator Rewards (Page {page}, {item_count} total)"]
    for r in data:
        lines.append("---")
        lines.append(f"- **Era:** {safe_get(r, 'era_id', default='N/A')}")
        lines.append(f"  Amount: {motes_to_cspr(safe_get(r, 'amount'))}")
        lines.append(f"  Timestamp: {format_timestamp(safe_get(r, 'timestamp'))}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"


@mcp.tool()
@handle_network_errors
async def get_validator_total_rewards(public_key: str) -> str:
    """
    Get the total rewards earned by a validator on the Casper Network.

    Args:
        public_key: The public key of the validator.
    """
    client = get_rest_client()
    result = await client.get(f"/validators/{public_key}/total-rewards")

    if result is None:
        val = 0
    else:
        val = safe_get(result, "data", default=0)

    lines = [
        "## Validator Total Rewards",
        f"- **Public Key:** {format_hash(public_key)}",
        f"- **Total Rewards:** {motes_to_cspr(val)}",
    ]
    return "\n".join(lines) + "\n"


@mcp.tool()
@handle_network_errors
async def get_historical_validator_performance(
    public_key: str,
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get historical performance scores for a specific validator on the Casper Network.
    """
    client = get_rest_client()
    result = await client.get(
        f"/validators/{public_key}/historical-performance",
        params={"page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return f"No performance data found for validator: {public_key}"

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return f"No performance data found for validator: {public_key}"

    lines = [f"## Validator Historical Performance (Page {page}, {item_count} total)"]
    for p in data:
        era = safe_get(p, "era_id", default="N/A")
        score = _format_double(safe_get(p, "score"))
        lines.append(f"- **Era {era}:** Score: {score}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"


@mcp.tool()
@handle_network_errors
async def get_historical_validator_average_performance(
    public_key: str,
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get historical average performance for a specific validator on the Casper Network.
    """
    client = get_rest_client()
    result = await client.get(
        f"/validators/{public_key}/historical-average-performance",
        params={"page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return f"No average performance data found for validator: {public_key}"

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return f"No average performance data found for validator: {public_key}"

    lines = [f"## Validator Historical Average Performance (Page {page}, {item_count} total)"]
    for p in data:
        era = safe_get(p, "era_id", default="N/A")
        score = _format_double(safe_get(p, "average_score"))
        lines.append(f"- **Era {era}:** Average Score: {score}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"


@mcp.tool()
@handle_network_errors
async def get_historical_validators_average_performance(
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get historical average performance for all validators on the Casper Network.
    """
    client = get_rest_client()
    result = await client.get(
        "/validators/historical-average-performance",
        params={"page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return "No validators average performance data found."

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return "No validators average performance data found."

    lines = [f"## Validators Historical Average Performance (Page {page}, {item_count} total)"]
    for p in data:
        era = safe_get(p, "era_id", default="N/A")
        pk = format_hash(safe_get(p, "public_key"))
        score = _format_double(safe_get(p, "score"))
        lines.append(f"- **Era {era}:** {pk} | Score: {score}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"


@mcp.tool()
@handle_network_errors
async def get_validator_era_rewards(
    public_key: str,
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get validator rewards aggregated by era on the Casper Network.
    """
    client = get_rest_client()
    result = await client.get(
        f"/validators/{public_key}/era-rewards",
        params={"page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return f"No era rewards found for validator: {public_key}"

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return f"No era rewards found for validator: {public_key}"

    lines = [f"## Validator Era Rewards (Page {page}, {item_count} total)"]
    for r in data:
        lines.append("---")
        lines.append(f"- **Era:** {safe_get(r, 'era_id', default='N/A')}")
        lines.append(f"  Amount: {motes_to_cspr(safe_get(r, 'amount'))}")
        lines.append(f"  Timestamp: {format_timestamp(safe_get(r, 'timestamp'))}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"
