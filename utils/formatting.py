"""
utils/formatting.py — Human-readable response formatters for Casper data.
=========================================================================
KinetiFi Casper MCP Server — Python Port

Design rules (from .ai_rules):
  - All mote-to-CSPR conversions use the Python `decimal` module.  Float
    arithmetic is strictly forbidden here to prevent IEEE 754 rounding
    errors on blockchain balances.
  - Every function accepts None / missing values gracefully and returns
    a human-readable sentinel ("N/A", "Unknown", etc.) rather than
    propagating exceptions to the MCP tool layer.
  - No external dependencies — this module imports only from the Python
    standard library.
"""

from __future__ import annotations

import math
from datetime import datetime, timezone
from decimal import ROUND_DOWN, Decimal
from typing import Any, Optional, Union

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# 1 CSPR = 1,000,000,000 motes exactly.
_MOTES_PER_CSPR: Decimal = Decimal("1000000000")

# Display precision for CSPR amounts: 9 decimal places (1 mote = 10⁻⁹ CSPR).
_CSPR_QUANTIZE = Decimal("0.000000001")

# Display cap for "large number" formatting (billions / millions / thousands).
_BILLION: Decimal = Decimal("1000000000")
_MILLION: Decimal = Decimal("1000000")
_THOUSAND: Decimal = Decimal("1000")


# ---------------------------------------------------------------------------
# Mote / CSPR conversions
# ---------------------------------------------------------------------------


def motes_to_cspr(motes: Optional[Union[int, str, Decimal]]) -> str:
    """
    Convert a raw mote value to a human-readable CSPR string.

    Uses Decimal arithmetic throughout — no float ever touches a mote value.

    Args:
        motes: Integer mote count (as int, str, or Decimal).  None or empty
               string returns "N/A".

    Returns:
        A formatted string such as "1,234.567890000 CSPR" or "N/A".

    Examples:
        >>> motes_to_cspr(1_000_000_000)
        '1.000000000 CSPR'
        >>> motes_to_cspr("500000000")
        '0.500000000 CSPR'
        >>> motes_to_cspr(None)
        'N/A'
    """
    if motes is None or motes == "" or motes == "null":
        return "N/A"

    try:
        raw = Decimal(str(motes))
    except Exception:  # noqa: BLE001
        return "N/A"

    is_negative = raw < Decimal(0)
    abs_raw = abs(raw)

    # Divide with full Decimal precision, then quantize to 9 d.p.
    cspr = (abs_raw / _MOTES_PER_CSPR).quantize(_CSPR_QUANTIZE, rounding=ROUND_DOWN)

    # Convert to a plain fixed-point string to avoid Decimal scientific
    # notation (e.g. "0E-9" or "1E-9") for very small values.
    # format(cspr, 'f') always produces decimal notation.
    cspr_str = format(cspr, "f")

    # Split into integer and fractional parts for comma formatting.
    if "." in cspr_str:
        whole, _, frac = cspr_str.partition(".")
    else:
        whole = cspr_str
        frac = ""

    frac = frac.ljust(9, "0")[:9]  # guarantee exactly 9 decimal digits

    try:
        formatted_whole = f"{int(whole):,}"
    except ValueError:
        formatted_whole = whole

    sign = "-" if is_negative else ""
    return f"{sign}{formatted_whole}.{frac} CSPR"


def sum_motes(*mote_values: Optional[Union[int, str, Decimal]]) -> Optional[str]:
    """
    Sum multiple mote values and return the total as a plain decimal string.

    All arithmetic is performed with Decimal to maintain absolute precision.
    Values that cannot be parsed are silently skipped.  Returns None if
    no parseable values were provided.

    Args:
        *mote_values: Arbitrary number of mote values (int, str, Decimal, None).

    Returns:
        The total as a plain string (e.g. "1500000000") or None.

    Examples:
        >>> sum_motes(500_000_000, "500000000")
        '1000000000'
        >>> sum_motes(None, "", None)
        None
    """
    total = Decimal(0)
    any_parsed = False

    for m in mote_values:
        if m is None or m == "" or m == "null":
            continue
        try:
            total += Decimal(str(m))
            any_parsed = True
        except Exception:  # noqa: BLE001
            continue

    if not any_parsed:
        return None

    # Return as a plain integer string (no decimal point) because motes
    # are always whole numbers.
    return str(int(total))


def motes_to_cspr_decimal(motes: Optional[Union[int, str, Decimal]]) -> Optional[Decimal]:
    """
    Return the raw Decimal CSPR value (no formatting) for programmatic use.

    Useful when a tool needs to do further arithmetic before formatting.

    Returns None for unparseable input.
    """
    if motes is None or motes == "" or motes == "null":
        return None
    try:
        return (Decimal(str(motes)) / _MOTES_PER_CSPR).quantize(
            _CSPR_QUANTIZE, rounding=ROUND_DOWN
        )
    except Exception:  # noqa: BLE001
        return None


# ---------------------------------------------------------------------------
# Timestamp / date formatters
# ---------------------------------------------------------------------------


def format_timestamp(ts: Optional[str]) -> str:
    """
    Parse an ISO-8601 / RFC-3339 timestamp string and return a readable UTC
    representation.

    Handles common Casper node timestamp formats:
      - "2024-01-15T12:34:56.789Z"
      - "2024-01-15T12:34:56Z"
      - "2024-01-15T12:34:56+00:00"

    Returns "N/A" for None, empty, or unparseable inputs.
    """
    if not ts:
        return "N/A"
    try:
        # Replace trailing 'Z' with '+00:00' for fromisoformat compatibility.
        normalised = ts.strip().replace("Z", "+00:00")
        dt = datetime.fromisoformat(normalised)
        utc_dt = dt.astimezone(timezone.utc)
        return utc_dt.strftime("%Y-%m-%d %H:%M:%S UTC")
    except Exception:  # noqa: BLE001
        return ts  # Return original string if parsing fails


def format_unix_seconds(epoch: Optional[Union[int, float, str]]) -> str:
    """
    Convert a Unix epoch (seconds) integer/float to a human-readable UTC string.

    Returns "N/A" for None or unparseable inputs.
    """
    if epoch is None or epoch == "":
        return "N/A"
    try:
        dt = datetime.fromtimestamp(float(epoch), tz=timezone.utc)
        return dt.strftime("%Y-%m-%d %H:%M:%S UTC")
    except Exception:  # noqa: BLE001
        return "N/A"


# ---------------------------------------------------------------------------
# Numeric / percentage formatters
# ---------------------------------------------------------------------------


def format_percentage(
    value: Optional[Union[float, int, str, Decimal]],
    precision: int = 2,
) -> str:
    """
    Format a fraction (0.0–1.0) or percentage (0–100) as a percentage string.

    Automatically detects if the value is in the 0–1 range (fraction) or
    the 0–100 range (already a percentage) based on magnitude.

    Args:
        value:     The numeric value (fraction or percentage).
        precision: Number of decimal places (default 2).

    Returns:
        E.g. "98.50%" or "N/A".
    """
    if value is None or value == "":
        return "N/A"
    try:
        v = float(value)
        if math.isnan(v) or math.isinf(v):
            return "N/A"
        # Heuristic: treat values ≤ 1.0 as fractions → multiply by 100.
        if abs(v) <= 1.0:
            v *= 100.0
        return f"{v:.{precision}f}%"
    except Exception:  # noqa: BLE001
        return "N/A"


def format_number(
    value: Optional[Union[int, float, str, Decimal]],
    precision: int = 0,
) -> str:
    """
    Format a number with thousands separators and optional decimal places.

    Args:
        value:     Numeric value.
        precision: Decimal places (default 0 → integer display).

    Returns:
        E.g. "1,234,567" or "1,234.57" or "N/A".
    """
    if value is None or value == "":
        return "N/A"
    try:
        v = float(value)
        if math.isnan(v) or math.isinf(v):
            return "N/A"
        if precision == 0:
            return f"{int(round(v)):,}"
        return f"{v:,.{precision}f}"
    except Exception:  # noqa: BLE001
        return str(value)


def format_double(
    value: Optional[Union[float, int, str]],
    precision: int = 4,
) -> str:
    """
    Format a floating-point value for display.

    Unlike format_number, this is intended for scientific / ratio values
    that don't need thousands separators.

    Returns "N/A" for None or non-parseable inputs.
    """
    if value is None or value == "":
        return "N/A"
    try:
        v = float(value)
        if math.isnan(v) or math.isinf(v):
            return "N/A"
        return f"{v:.{precision}f}"
    except Exception:  # noqa: BLE001
        return "N/A"


def format_decimal(
    value: Optional[Union[str, Decimal, int, float]],
    precision: int = 9,
) -> str:
    """
    Format a Decimal value with configurable precision.

    Uses Decimal arithmetic — safe for financial values.

    Returns "N/A" for None or unparseable inputs.
    """
    if value is None or value == "":
        return "N/A"
    try:
        d = Decimal(str(value))
        quantizer = Decimal(10) ** -precision
        formatted = d.quantize(quantizer, rounding=ROUND_DOWN)
        return str(formatted)
    except Exception:  # noqa: BLE001
        return "N/A"


# ---------------------------------------------------------------------------
# Hash / hex formatters
# ---------------------------------------------------------------------------


def format_hash(h: Optional[str], length: int = 10) -> str:
    """
    Shorten a long hex hash for display, keeping the first and last `length`
    characters separated by "…".

    Args:
        h:      Full hex hash string (with or without "0x" prefix).
        length: Number of characters to keep on each side (default 10).

    Returns:
        E.g. "0102030405…f6f7f8f9fa" or "N/A".

    Examples:
        >>> format_hash("0102030405060708091011121314151617181920", 4)
        '01020304…17181920'
    """
    if not h:
        return "N/A"
    clean = h.strip()
    # Strip 0x prefix for length calculation.
    prefix = ""
    if clean.lower().startswith("0x"):
        prefix = "0x"
        clean = clean[2:]
    if len(clean) <= length * 2:
        return h  # Short enough — return as-is
    return f"{prefix}{clean[:length]}…{clean[-length:]}"


def format_public_key(pk: Optional[str]) -> str:
    """
    Shorten a Casper public key (which includes a 2-char algorithm prefix)
    for display, retaining the first 14 and last 8 characters.

    Returns "N/A" for None.
    """
    if not pk:
        return "N/A"
    clean = pk.strip()
    if len(clean) <= 22:
        return clean
    return f"{clean[:14]}…{clean[-8:]}"


# ---------------------------------------------------------------------------
# Boolean / status formatters
# ---------------------------------------------------------------------------


def format_bool(value: Optional[Any], true_label: str = "Yes", false_label: str = "No") -> str:
    """
    Coerce any truthy/falsy value to a human-readable label.

    Understands JSON strings "true"/"false" in addition to Python bools.

    Args:
        value:       Any value.
        true_label:  String returned for truthy values (default "Yes").
        false_label: String returned for falsy values (default "No").

    Returns:
        true_label, false_label, or "N/A" for None.
    """
    if value is None:
        return "N/A"
    if isinstance(value, bool):
        return true_label if value else false_label
    if isinstance(value, str):
        if value.lower() in ("true", "1", "yes"):
            return true_label
        if value.lower() in ("false", "0", "no"):
            return false_label
        return "N/A"
    return true_label if bool(value) else false_label


def format_status(value: Optional[str]) -> str:
    """
    Title-case a raw status string (e.g. "executed" → "Executed").

    Returns "Unknown" for None.
    """
    if not value:
        return "Unknown"
    return value.strip().title()


# ---------------------------------------------------------------------------
# Generic "safe get" helper
# ---------------------------------------------------------------------------


def safe_get(obj: Optional[dict], *keys: str, default: Any = "N/A") -> Any:
    """
    Safely traverse a nested dict / list structure.

    Args:
        obj:     The root dict (or None).
        *keys:   Sequence of keys (str) or indices (int as str) to traverse.
        default: Value returned when any key is missing or obj is None.

    Returns:
        The value at the nested path, or default.

    Examples:
        >>> safe_get({"a": {"b": 42}}, "a", "b")
        42
        >>> safe_get(None, "a")
        'N/A'
        >>> safe_get({"a": [1, 2, 3]}, "a", "1")
        2
    """
    if obj is None:
        return default
    current: Any = obj
    for key in keys:
        if current is None:
            return default
        if isinstance(current, dict):
            current = current.get(key)
        elif isinstance(current, (list, tuple)):
            try:
                current = current[int(key)]
            except (IndexError, ValueError, TypeError):
                return default
        else:
            return default
    return current if current is not None else default
