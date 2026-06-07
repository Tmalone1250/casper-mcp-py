"""
tools/network.py — Network and Status Tools
===========================================
KinetiFi Casper MCP Server — Python Port

Exposes read-only tools to query Casper Network auction metrics, era details,
and CSPR supply statistics via the CSPR.Cloud REST API.
"""

from __future__ import annotations

from server import mcp
from utils.client import get_rest_client
from utils.config import get_config
from utils.formatting import (
    format_number,
    format_percentage,
    format_unix_seconds,
    motes_to_cspr,
    safe_get,
)


@mcp.tool()
async def get_network_status() -> str:
    """
    Get current Casper Network status including active validators, era info, and total stake.
    """
    client = get_rest_client()
    config = get_config()
    network_title = config.network.title()

    result = await client.get("/auction-metrics")
    if not result or "data" not in result or result["data"] is None:
        return "Unable to retrieve network status."

    metrics = result["data"]
    
    current_era = safe_get(metrics, "current_era_id")
    active_validators = format_number(safe_get(metrics, "active_validator_number"))
    total_bids = format_number(safe_get(metrics, "total_bids_number"))
    active_bids = format_number(safe_get(metrics, "active_bids_number"))
    total_active_era_stake = motes_to_cspr(safe_get(metrics, "total_active_era_stake"))

    lines = [
        f"## Casper Network Status ({network_title})",
        f"- **Current Era:** {current_era}",
        f"- **Active Validators:** {active_validators}",
        f"- **Total Bids:** {total_bids}",
        f"- **Active Bids:** {active_bids}",
        f"- **Total Active Era Stake:** {total_active_era_stake}",
    ]
    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_era_info() -> str:
    """
    Get current Casper Network era information from auction metrics.
    """
    client = get_rest_client()
    config = get_config()
    network_title = config.network.title()

    result = await client.get("/auction-metrics")
    if not result or "data" not in result or result["data"] is None:
        return "Unable to retrieve era info."

    metrics = result["data"]

    current_era = safe_get(metrics, "current_era_id")
    active_validators = format_number(safe_get(metrics, "active_validator_number"))
    total_active_era_stake = motes_to_cspr(safe_get(metrics, "total_active_era_stake"))

    lines = [
        f"## Era Information ({network_title})",
        f"- **Current Era ID:** {current_era}",
        f"- **Active Validators:** {active_validators}",
        f"- **Total Active Era Stake:** {total_active_era_stake}",
    ]
    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_supply_info() -> str:
    """
    Get CSPR token supply information including total and circulating supply.
    """
    client = get_rest_client()

    result = await client.get("/supply")
    if not result or "data" not in result or result["data"] is None:
        return "Unable to retrieve supply info."

    supply = result["data"]

    token = safe_get(supply, "token", default="CSPR")
    total_supply = motes_to_cspr(safe_get(supply, "total"))
    circulating_supply = motes_to_cspr(safe_get(supply, "circulating"))

    lines = [
        "## CSPR Supply Information",
        f"- **Token:** {token}",
        f"- **Total Supply:** {total_supply}",
        f"- **Circulating Supply:** {circulating_supply}",
    ]

    total_annual = safe_get(supply, "total_annual_issuance", default=None)
    if total_annual is not None:
        lines.append(f"- **Total Annual Issuance:** {format_percentage(total_annual, precision=4)}")

    staking_rewards = safe_get(supply, "annual_staking_rewards_issuance", default=None)
    if staking_rewards is not None:
        lines.append(f"- **Annual Staking Rewards Issuance:** {format_percentage(staking_rewards, precision=4)}")

    ecosystem_sustain = safe_get(supply, "annual_ecosystem_sustain_issuance", default=None)
    if ecosystem_sustain is not None:
        lines.append(f"- **Annual Ecosystem Sustain Issuance:** {format_percentage(ecosystem_sustain, precision=4)}")

    last_updated = format_unix_seconds(safe_get(supply, "timestamp"))
    lines.append(f"- **Last Updated:** {last_updated}")

    return "\n".join(lines) + "\n"
