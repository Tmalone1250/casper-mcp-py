"""
tools/currency.py — Currency Tools
==================================
KinetiFi Casper MCP Server — Python Port

Exposes read-only tools to query fiat and crypto currency rates for CSPR via the
CSPR.Cloud REST API. Ported from C# CurrencyTools.cs.
"""

from __future__ import annotations

from server import mcp
from utils.client import get_rest_client
from utils.formatting import format_timestamp, safe_get

_PAGE_HARD_MAX = 250


def _page_size(requested: int) -> int:
    return min(max(1, requested), _PAGE_HARD_MAX)


def _pagination_footer(page: int, result: dict) -> str:
    page_count = safe_get(result, "page_count", default="?")
    return f"\nPage {page} of {page_count}"


@mcp.tool()
async def get_current_currency_rate(currency_id: str) -> str:
    """
    Get the current CSPR exchange rate for a specific currency.

    Args:
        currency_id: The currency ID (e.g., '1' for USD).
    """
    client = get_rest_client()
    result = await client.get(f"/rates/{currency_id}/current")

    if result is None:
        return f"Currency rate not found for currency ID: {currency_id}"

    rate = safe_get(result, "data")
    if not rate or not isinstance(rate, dict):
        if "amount" in result:
            rate = result
        else:
            return f"Currency rate not found for currency ID: {currency_id}"

    lines = [
        "## Current Currency Rate",
        f"- **Currency ID:** {safe_get(rate, 'currency_id', default='N/A')}",
        f"- **Rate:** {safe_get(rate, 'amount', default='N/A')}",
        f"- **Timestamp:** {format_timestamp(safe_get(rate, 'created'))}",
    ]

    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_historical_currency_rates(
    currency_id: str,
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get historical CSPR exchange rates for a specific currency.

    Args:
        currency_id: The currency ID (e.g., '1' for USD).
    """
    client = get_rest_client()
    result = await client.get(
        f"/rates/{currency_id}",
        params={"page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return f"No historical rates found for currency ID: {currency_id}"

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return f"No historical rates found for currency ID: {currency_id}"

    lines = [f"## Historical Currency Rates (Page {page}, {item_count} total)"]

    for rate in data:
        lines.append("---")
        amount = safe_get(rate, "amount", default="N/A")
        ts = format_timestamp(safe_get(rate, "created"))
        lines.append(f"- **Rate:** {amount} | **Timestamp:** {ts}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_currencies(
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get a list of supported currencies for CSPR exchange rates.
    """
    client = get_rest_client()
    result = await client.get(
        "/currencies",
        params={"page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return "No currencies found."

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return "No currencies found."

    lines = [f"## Supported Currencies (Page {page}, {item_count} total)"]

    for currency in data:
        c_id = safe_get(currency, "id", default="N/A")
        code = safe_get(currency, "code", default="N/A")
        type_id = safe_get(currency, "type_id", default="N/A")
        lines.append(f"- **ID:** {c_id} | **Code:** {code} | **Type ID:** {type_id}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"
