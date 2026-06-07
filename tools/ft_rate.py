"""
tools/ft_rate.py — Fungible Token Rate Tools
============================================
KinetiFi Casper MCP Server — Python Port

Exposes read-only tools to query FT exchange rates and DEX rates
via the CSPR.Cloud REST API. Ported from C# FtRateTools.cs.
"""

from __future__ import annotations

from server import mcp
from utils.client import get_rest_client
from utils.formatting import format_double, format_hash, safe_get

_PAGE_HARD_MAX = 250


def _page_size(requested: int) -> int:
    return min(max(1, requested), _PAGE_HARD_MAX)


def _pagination_footer(page: int, result: dict) -> str:
    page_count = safe_get(result, "page_count", default="?")
    return f"\nPage {page} of {page_count}"


@mcp.tool()
async def get_ft_rate_latest(
    contract_package_hash: str,
    currency_id: str = "1",
) -> str:
    """
    Get the latest fungible token rate for a contract package on the Casper Network.

    Args:
        contract_package_hash: The contract package hash of the fungible token.
        currency_id:           Currency ID (default USD=1).
    """
    client = get_rest_client()
    result = await client.get(
        f"/ft/{contract_package_hash}/rates/latest",
        params={"currency_id": currency_id},
    )

    if result is None:
        return f"No rate data found for token: {contract_package_hash}"

    rate = safe_get(result, "data")
    if not rate or not isinstance(rate, dict):
        if "amount" in result:
            rate = result
        else:
            return f"No rate data found for token: {contract_package_hash}"

    lines = [
        "## Latest FT Rate",
        f"- **Token:** {format_hash(safe_get(rate, 'token_contract_package_hash'))}",
        f"- **Currency ID:** {safe_get(rate, 'currency_id', default='N/A')}",
        f"- **Amount:** {format_double(safe_get(rate, 'amount'))}",
        f"- **Volume:** {safe_get(rate, 'volume', default='N/A')}",
        f"- **DEX ID:** {safe_get(rate, 'dex_id', default='N/A')}",
        f"- **Transaction:** {format_hash(safe_get(rate, 'transaction_hash'))}",
        f"- **Timestamp:** {safe_get(rate, 'timestamp', default='N/A')}",
    ]

    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_ft_rates(
    contract_package_hash: str,
    currency_id: str = "1",
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get historical fungible token rates for a contract package on the Casper Network.
    """
    client = get_rest_client()
    result = await client.get(
        f"/ft/{contract_package_hash}/rates",
        params={"currency_id": currency_id, "page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return f"No rate history found for token: {contract_package_hash}"

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return f"No rate history found for token: {contract_package_hash}"

    lines = [f"## FT Rate History (Page {page}, {item_count} total)"]

    for rate in data:
        lines.append("---")
        amount = format_double(safe_get(rate, "amount"))
        cur = safe_get(rate, "currency_id", default="N/A")
        lines.append(f"- **Amount:** {amount} | Currency: {cur}")
        vol = safe_get(rate, "volume", default="N/A")
        dex = safe_get(rate, "dex_id", default="N/A")
        lines.append(f"  Volume: {vol} | DEX: {dex}")
        ts = safe_get(rate, "timestamp", default="N/A")
        lines.append(f"  Timestamp: {ts}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_ft_daily_rate_latest(
    contract_package_hash: str,
    currency_id: str = "1",
) -> str:
    """
    Get the latest daily aggregated fungible token rate on the Casper Network.
    """
    client = get_rest_client()
    result = await client.get(
        f"/ft/{contract_package_hash}/daily/latest",
        params={"currency_id": currency_id},
    )

    if result is None:
        return f"No daily rate data found for token: {contract_package_hash}"

    rate = safe_get(result, "data")
    if not rate or not isinstance(rate, dict):
        if "amount" in result:
            rate = result
        else:
            return f"No daily rate data found for token: {contract_package_hash}"

    lines = [
        "## Latest Daily FT Rate",
        f"- **Token:** {format_hash(safe_get(rate, 'token_contract_package_hash'))}",
        f"- **Currency ID:** {safe_get(rate, 'currency_id', default='N/A')}",
        f"- **Amount:** {format_double(safe_get(rate, 'amount'))}",
        f"- **Volume:** {safe_get(rate, 'volume', default='N/A')}",
        f"- **Date:** {safe_get(rate, 'date', default='N/A')}",
    ]

    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_ft_daily_rates(
    contract_package_hash: str,
    currency_id: str = "1",
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get historical daily aggregated fungible token rates on the Casper Network.
    """
    client = get_rest_client()
    result = await client.get(
        f"/ft/{contract_package_hash}/daily",
        params={"currency_id": currency_id, "page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return f"No daily rate history found for token: {contract_package_hash}"

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return f"No daily rate history found for token: {contract_package_hash}"

    lines = [f"## Daily FT Rate History (Page {page}, {item_count} total)"]

    for rate in data:
        lines.append("---")
        amount = format_double(safe_get(rate, "amount"))
        cur = safe_get(rate, "currency_id", default="N/A")
        lines.append(f"- **Amount:** {amount} | Currency: {cur}")
        vol = safe_get(rate, "volume", default="N/A")
        dt = safe_get(rate, "date", default="N/A")
        lines.append(f"  Volume: {vol} | Date: {dt}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_ft_dex_rate_latest(
    contract_package_hash: str,
    target_contract_package_hash: str,
) -> str:
    """
    Get the latest token-to-token DEX rate for a fungible token on the Casper Network.
    """
    client = get_rest_client()
    result = await client.get(
        f"/ft/{contract_package_hash}/dex/latest",
        params={"target_contract_package_hash": target_contract_package_hash},
    )

    if result is None:
        return f"No DEX rate data found for token: {contract_package_hash}"

    rate = safe_get(result, "data")
    if not rate or not isinstance(rate, dict):
        if "amount" in result:
            rate = result
        else:
            return f"No DEX rate data found for token: {contract_package_hash}"

    lines = [
        "## Latest FT DEX Rate",
        f"- **Token:** {format_hash(safe_get(rate, 'token_contract_package_hash'))}",
        f"- **Target Token:** {format_hash(safe_get(rate, 'target_token_contract_package_hash'))}",
        f"- **Amount:** {format_double(safe_get(rate, 'amount'))}",
        f"- **Volume:** {safe_get(rate, 'volume', default='N/A')}",
        f"- **DEX ID:** {safe_get(rate, 'dex_id', default='N/A')}",
        f"- **Transaction:** {format_hash(safe_get(rate, 'transaction_hash'))}",
        f"- **Timestamp:** {safe_get(rate, 'timestamp', default='N/A')}",
    ]

    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_ft_dex_rates(
    contract_package_hash: str,
    target_contract_package_hash: str,
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get historical token-to-token DEX rates for a fungible token on the Casper Network.
    """
    client = get_rest_client()
    result = await client.get(
        f"/ft/{contract_package_hash}/dex",
        params={
            "target_contract_package_hash": target_contract_package_hash,
            "page": page,
            "page_size": _page_size(page_size),
        },
    )

    if result is None:
        return f"No DEX rate history found for token: {contract_package_hash}"

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return f"No DEX rate history found for token: {contract_package_hash}"

    lines = [f"## FT DEX Rate History (Page {page}, {item_count} total)"]

    for rate in data:
        lines.append("---")
        amount = format_double(safe_get(rate, "amount"))
        lines.append(f"- **Amount:** {amount}")
        target = format_hash(safe_get(rate, "target_token_contract_package_hash"))
        lines.append(f"  Target: {target}")
        vol = safe_get(rate, "volume", default="N/A")
        dex = safe_get(rate, "dex_id", default="N/A")
        lines.append(f"  Volume: {vol} | DEX: {dex}")
        ts = safe_get(rate, "timestamp", default="N/A")
        lines.append(f"  Timestamp: {ts}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_ft_daily_dex_rate_latest(
    contract_package_hash: str,
    target_contract_package_hash: str,
) -> str:
    """
    Get the latest daily token-to-token DEX rate for a fungible token on the Casper Network.
    """
    client = get_rest_client()
    result = await client.get(
        f"/ft/{contract_package_hash}/dex/daily/latest",
        params={"target_contract_package_hash": target_contract_package_hash},
    )

    if result is None:
        return f"No daily DEX rate data found for token: {contract_package_hash}"

    rate = safe_get(result, "data")
    if not rate or not isinstance(rate, dict):
        if "amount" in result:
            rate = result
        else:
            return f"No daily DEX rate data found for token: {contract_package_hash}"

    lines = [
        "## Latest Daily FT DEX Rate",
        f"- **Token:** {format_hash(safe_get(rate, 'token_contract_package_hash'))}",
        f"- **Target Token:** {format_hash(safe_get(rate, 'target_token_contract_package_hash'))}",
        f"- **Amount:** {format_double(safe_get(rate, 'amount'))}",
        f"- **Volume:** {safe_get(rate, 'volume', default='N/A')}",
        f"- **DEX ID:** {safe_get(rate, 'dex_id', default='N/A')}",
        f"- **Date:** {safe_get(rate, 'date', default='N/A')}",
    ]

    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_ft_daily_dex_rates(
    contract_package_hash: str,
    target_contract_package_hash: str,
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get historical daily token-to-token DEX rates for a fungible token on the Casper Network.
    """
    client = get_rest_client()
    result = await client.get(
        f"/ft/{contract_package_hash}/dex/daily",
        params={
            "target_contract_package_hash": target_contract_package_hash,
            "page": page,
            "page_size": _page_size(page_size),
        },
    )

    if result is None:
        return f"No daily DEX rate history found for token: {contract_package_hash}"

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return f"No daily DEX rate history found for token: {contract_package_hash}"

    lines = [f"## Daily FT DEX Rate History (Page {page}, {item_count} total)"]

    for rate in data:
        lines.append("---")
        amount = format_double(safe_get(rate, "amount"))
        lines.append(f"- **Amount:** {amount}")
        target = format_hash(safe_get(rate, "target_token_contract_package_hash"))
        lines.append(f"  Target: {target}")
        vol = safe_get(rate, "volume", default="N/A")
        dex = safe_get(rate, "dex_id", default="N/A")
        lines.append(f"  Volume: {vol} | DEX: {dex}")
        dt = safe_get(rate, "date", default="N/A")
        lines.append(f"  Date: {dt}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"
