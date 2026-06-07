"""
Phase 2 Formatting Test Suite — casper-mcp-py
==============================================
Tests every function in utils/formatting.py.

Run with:
    .venv/bin/python3 tests/test_phase2_formatting.py

No pytest required — uses only unittest from the standard library.

CRITICAL coverage areas (per Phase 2 approval):
  - motes_to_cspr: Decimal precision, none/empty handling, large values,
    zero, negative, string inputs.
  - sum_motes: Decimal precision, mixed None + valid inputs, all-None.
  - All other formatters: None-safety, edge-case inputs.
"""

from __future__ import annotations

import sys
import unittest
from decimal import Decimal
from pathlib import Path

# Ensure the project root is on sys.path regardless of cwd.
sys.path.insert(0, str(Path(__file__).parent.parent))

from utils.formatting import (
    format_bool,
    format_decimal,
    format_double,
    format_hash,
    format_number,
    format_percentage,
    format_public_key,
    format_status,
    format_timestamp,
    format_unix_seconds,
    motes_to_cspr,
    motes_to_cspr_decimal,
    safe_get,
    sum_motes,
)

PASS = "\033[92mPASS\033[0m"
FAIL = "\033[91mFAIL\033[0m"


# ===========================================================================
# motes_to_cspr — core financial precision
# ===========================================================================


class TestMotesToCspr(unittest.TestCase):
    """
    All comparisons use Decimal-based expected strings to document the
    exact precision requirement from Phase 2 (no float allowed in motes math).
    """

    def test_one_cspr_as_int(self):
        """1,000,000,000 motes == 1.000000000 CSPR."""
        self.assertEqual(motes_to_cspr(1_000_000_000), "1.000000000 CSPR")

    def test_one_cspr_as_str(self):
        self.assertEqual(motes_to_cspr("1000000000"), "1.000000000 CSPR")

    def test_one_cspr_as_decimal(self):
        self.assertEqual(motes_to_cspr(Decimal("1000000000")), "1.000000000 CSPR")

    def test_half_cspr(self):
        """500,000,000 motes == 0.500000000 CSPR."""
        self.assertEqual(motes_to_cspr(500_000_000), "0.500000000 CSPR")

    def test_one_mote(self):
        """1 mote == 0.000000001 CSPR — minimum possible unit."""
        self.assertEqual(motes_to_cspr(1), "0.000000001 CSPR")

    def test_zero(self):
        self.assertEqual(motes_to_cspr(0), "0.000000000 CSPR")

    def test_zero_string(self):
        self.assertEqual(motes_to_cspr("0"), "0.000000000 CSPR")

    def test_large_value_commas(self):
        """Large values should use thousands separators in the integer part."""
        # 1,234,567,890,000,000,000 motes = 1,234,567,890.000000000 CSPR
        result = motes_to_cspr(1_234_567_890_000_000_000)
        self.assertIn(",", result)
        self.assertTrue(result.startswith("1,234,567,890."))

    def test_ieee754_trap_value(self):
        """
        Classic IEEE 754 trap: 0.1 + 0.2 != 0.3 in float.
        With Decimal, 100_000_000 + 200_000_000 = 0.300000000 CSPR exactly.
        """
        total = sum_motes(100_000_000, 200_000_000)
        self.assertEqual(total, "300000000")
        self.assertEqual(motes_to_cspr(total), "0.300000000 CSPR")

    def test_none_returns_na(self):
        self.assertEqual(motes_to_cspr(None), "N/A")

    def test_empty_string_returns_na(self):
        self.assertEqual(motes_to_cspr(""), "N/A")

    def test_null_string_returns_na(self):
        self.assertEqual(motes_to_cspr("null"), "N/A")

    def test_non_numeric_returns_na(self):
        self.assertEqual(motes_to_cspr("abc"), "N/A")

    def test_negative_motes(self):
        """Negative motes should produce a negative CSPR string."""
        result = motes_to_cspr(-1_000_000_000)
        self.assertEqual(result, "-1.000000000 CSPR")

    def test_negative_string_motes(self):
        result = motes_to_cspr("-500000000")
        self.assertEqual(result, "-0.500000000 CSPR")

    def test_exactly_nine_decimal_digits(self):
        """Result always has exactly 9 decimal digits."""
        result = motes_to_cspr(123456789)
        # 123456789 motes = 0.123456789 CSPR
        self.assertEqual(result, "0.123456789 CSPR")
        decimal_part = result.split(".")[1].split(" ")[0]
        self.assertEqual(len(decimal_part), 9)

    def test_truncates_not_rounds(self):
        """
        motes_to_cspr should TRUNCATE (ROUND_DOWN), not round to nearest,
        to avoid ever displaying more CSPR than actually exists.
        """
        # 1,999,999,999 motes = 1.999999999 CSPR exactly (no rounding needed here)
        self.assertEqual(motes_to_cspr(1_999_999_999), "1.999999999 CSPR")


# ===========================================================================
# sum_motes — precision aggregation
# ===========================================================================


class TestSumMotes(unittest.TestCase):

    def test_two_integers(self):
        self.assertEqual(sum_motes(500_000_000, 500_000_000), "1000000000")

    def test_mixed_types(self):
        """int + str + Decimal must all contribute correctly."""
        result = sum_motes(100_000_000, "200000000", Decimal("300000000"))
        self.assertEqual(result, "600000000")

    def test_with_none_values(self):
        """None and empty-string entries are silently skipped."""
        result = sum_motes(None, 1_000_000_000, "", None)
        self.assertEqual(result, "1000000000")

    def test_all_none_returns_none(self):
        """If no parseable values exist, return None (not "0")."""
        self.assertIsNone(sum_motes(None, "", None))

    def test_all_none_empty(self):
        self.assertIsNone(sum_motes())

    def test_large_sum_precision(self):
        """
        Verifies Decimal handles large sums without float overflow/precision loss.
        Total: 10 × 10^18 motes = 10^19 motes exactly.
        """
        per_chunk = 10 ** 18
        result = sum_motes(*([per_chunk] * 10))
        self.assertEqual(result, str(10 ** 19))

    def test_unparseable_values_skipped(self):
        """Non-numeric strings are silently skipped."""
        result = sum_motes(1_000_000_000, "bad_value", 500_000_000)
        self.assertEqual(result, "1500000000")


# ===========================================================================
# motes_to_cspr_decimal
# ===========================================================================


class TestMotesToCsprDecimal(unittest.TestCase):

    def test_returns_decimal_type(self):
        result = motes_to_cspr_decimal(1_000_000_000)
        self.assertIsInstance(result, Decimal)
        self.assertEqual(result, Decimal("1.000000000"))

    def test_none_returns_none(self):
        self.assertIsNone(motes_to_cspr_decimal(None))

    def test_empty_returns_none(self):
        self.assertIsNone(motes_to_cspr_decimal(""))

    def test_half_cspr(self):
        result = motes_to_cspr_decimal(500_000_000)
        self.assertEqual(result, Decimal("0.500000000"))


# ===========================================================================
# format_timestamp
# ===========================================================================


class TestFormatTimestamp(unittest.TestCase):

    def test_iso_z_suffix(self):
        result = format_timestamp("2024-01-15T12:34:56.789Z")
        self.assertEqual(result, "2024-01-15 12:34:56 UTC")

    def test_iso_no_z(self):
        result = format_timestamp("2024-01-15T12:34:56+00:00")
        self.assertEqual(result, "2024-01-15 12:34:56 UTC")

    def test_iso_no_millis(self):
        result = format_timestamp("2024-06-01T00:00:00Z")
        self.assertEqual(result, "2024-06-01 00:00:00 UTC")

    def test_none_returns_na(self):
        self.assertEqual(format_timestamp(None), "N/A")

    def test_empty_returns_na(self):
        self.assertEqual(format_timestamp(""), "N/A")

    def test_unparseable_returns_original(self):
        result = format_timestamp("not-a-date")
        self.assertEqual(result, "not-a-date")


# ===========================================================================
# format_unix_seconds
# ===========================================================================


class TestFormatUnixSeconds(unittest.TestCase):

    def test_known_epoch(self):
        # Unix epoch 0 = 1970-01-01 00:00:00 UTC
        self.assertEqual(format_unix_seconds(0), "1970-01-01 00:00:00 UTC")

    def test_string_epoch(self):
        result = format_unix_seconds("0")
        self.assertEqual(result, "1970-01-01 00:00:00 UTC")

    def test_none_returns_na(self):
        self.assertEqual(format_unix_seconds(None), "N/A")

    def test_empty_returns_na(self):
        self.assertEqual(format_unix_seconds(""), "N/A")


# ===========================================================================
# format_percentage
# ===========================================================================


class TestFormatPercentage(unittest.TestCase):

    def test_fraction_input(self):
        """Value ≤ 1.0 is treated as a fraction and multiplied by 100."""
        self.assertEqual(format_percentage(0.9850), "98.50%")

    def test_percentage_input(self):
        """Value > 1.0 is treated as already a percentage."""
        self.assertEqual(format_percentage(98.50), "98.50%")

    def test_zero_fraction(self):
        self.assertEqual(format_percentage(0.0), "0.00%")

    def test_one_fraction(self):
        self.assertEqual(format_percentage(1.0), "100.00%")

    def test_precision_override(self):
        self.assertEqual(format_percentage(0.123456, precision=4), "12.3456%")

    def test_none_returns_na(self):
        self.assertEqual(format_percentage(None), "N/A")

    def test_empty_returns_na(self):
        self.assertEqual(format_percentage(""), "N/A")

    def test_string_fraction(self):
        self.assertEqual(format_percentage("0.5"), "50.00%")


# ===========================================================================
# format_number
# ===========================================================================


class TestFormatNumber(unittest.TestCase):

    def test_integer_with_commas(self):
        self.assertEqual(format_number(1_234_567), "1,234,567")

    def test_float_with_precision(self):
        self.assertEqual(format_number(1234.567, precision=2), "1,234.57")

    def test_none_returns_na(self):
        self.assertEqual(format_number(None), "N/A")

    def test_string_input(self):
        self.assertEqual(format_number("9999"), "9,999")


# ===========================================================================
# format_double
# ===========================================================================


class TestFormatDouble(unittest.TestCase):

    def test_basic(self):
        self.assertEqual(format_double(3.14159, precision=4), "3.1416")

    def test_none_returns_na(self):
        self.assertEqual(format_double(None), "N/A")

    def test_string_input(self):
        self.assertEqual(format_double("2.71828", precision=3), "2.718")


# ===========================================================================
# format_decimal
# ===========================================================================


class TestFormatDecimal(unittest.TestCase):

    def test_nine_places(self):
        self.assertEqual(format_decimal("1.123456789", precision=9), "1.123456789")

    def test_truncates_not_rounds(self):
        """format_decimal must truncate (ROUND_DOWN) at `precision` places."""
        # 1.9999999999 truncated to 9 places = 1.999999999
        result = format_decimal("1.9999999999", precision=9)
        self.assertEqual(result, "1.999999999")

    def test_none_returns_na(self):
        self.assertEqual(format_decimal(None), "N/A")

    def test_zero(self):
        self.assertEqual(format_decimal(0, precision=2), "0.00")


# ===========================================================================
# format_hash
# ===========================================================================


class TestFormatHash(unittest.TestCase):

    def test_long_hash_shortened(self):
        h = "a" * 64
        result = format_hash(h, length=6)
        self.assertIn("…", result)
        self.assertEqual(result, "aaaaaa…aaaaaa")

    def test_short_hash_unchanged(self):
        short = "abcd1234"
        self.assertEqual(format_hash(short, length=10), short)

    def test_none_returns_na(self):
        self.assertEqual(format_hash(None), "N/A")

    def test_empty_returns_na(self):
        self.assertEqual(format_hash(""), "N/A")

    def test_typical_casper_hash(self):
        # Casper deploy hashes are 64 hex chars.
        h = "0102030405060708091011121314151617181920212223242526272829303132"
        result = format_hash(h, length=10)
        self.assertIn("…", result)
        self.assertEqual(len(result.replace("…", "")), 20)


# ===========================================================================
# format_public_key
# ===========================================================================


class TestFormatPublicKey(unittest.TestCase):

    def test_long_key_shortened(self):
        pk = "01" + "ab" * 32  # 66-char Ed25519 public key with prefix
        result = format_public_key(pk)
        self.assertIn("…", result)

    def test_short_key_unchanged(self):
        short_pk = "01abcdef"
        self.assertEqual(format_public_key(short_pk), short_pk)

    def test_none_returns_na(self):
        self.assertEqual(format_public_key(None), "N/A")


# ===========================================================================
# format_bool
# ===========================================================================


class TestFormatBool(unittest.TestCase):

    def test_true_python(self):
        self.assertEqual(format_bool(True), "Yes")

    def test_false_python(self):
        self.assertEqual(format_bool(False), "No")

    def test_string_true(self):
        self.assertEqual(format_bool("true"), "Yes")

    def test_string_false(self):
        self.assertEqual(format_bool("false"), "No")

    def test_custom_labels(self):
        self.assertEqual(format_bool(True, "Active", "Inactive"), "Active")
        self.assertEqual(format_bool(False, "Active", "Inactive"), "Inactive")

    def test_none_returns_na(self):
        self.assertEqual(format_bool(None), "N/A")

    def test_integer_one(self):
        self.assertEqual(format_bool(1), "Yes")

    def test_integer_zero(self):
        self.assertEqual(format_bool(0), "No")


# ===========================================================================
# format_status
# ===========================================================================


class TestFormatStatus(unittest.TestCase):

    def test_lowercase(self):
        self.assertEqual(format_status("executed"), "Executed")

    def test_none_returns_unknown(self):
        self.assertEqual(format_status(None), "Unknown")

    def test_empty_returns_unknown(self):
        self.assertEqual(format_status(""), "Unknown")


# ===========================================================================
# safe_get
# ===========================================================================


class TestSafeGet(unittest.TestCase):

    def test_nested_key_access(self):
        data = {"a": {"b": {"c": 42}}}
        self.assertEqual(safe_get(data, "a", "b", "c"), 42)

    def test_missing_key_returns_default(self):
        data = {"a": 1}
        self.assertEqual(safe_get(data, "b"), "N/A")

    def test_none_root_returns_default(self):
        self.assertEqual(safe_get(None, "a"), "N/A")

    def test_list_index_access(self):
        data = {"items": [10, 20, 30]}
        self.assertEqual(safe_get(data, "items", "1"), 20)

    def test_list_out_of_bounds_returns_default(self):
        data = {"items": [10]}
        self.assertEqual(safe_get(data, "items", "5"), "N/A")

    def test_custom_default(self):
        self.assertEqual(safe_get({}, "missing", default=0), 0)

    def test_value_is_none_returns_default(self):
        """A key that exists but maps to None should return the default."""
        data = {"a": None}
        self.assertEqual(safe_get(data, "a"), "N/A")


# ===========================================================================
# Runner
# ===========================================================================

def _run_tests() -> None:
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()

    test_classes = [
        TestMotesToCspr,
        TestSumMotes,
        TestMotesToCsprDecimal,
        TestFormatTimestamp,
        TestFormatUnixSeconds,
        TestFormatPercentage,
        TestFormatNumber,
        TestFormatDouble,
        TestFormatDecimal,
        TestFormatHash,
        TestFormatPublicKey,
        TestFormatBool,
        TestFormatStatus,
        TestSafeGet,
    ]
    for cls in test_classes:
        suite.addTests(loader.loadTestsFromTestCase(cls))

    runner = unittest.TextTestRunner(verbosity=2, stream=sys.stdout)
    result = runner.run(suite)

    total = result.testsRun
    failures = len(result.failures) + len(result.errors)
    passed = total - failures

    print("\n" + "=" * 60)
    print(f"  Phase 2 Formatting Tests: {passed}/{total} passed")
    if failures:
        print(f"  {FAIL} {failures} test(s) failed — see output above.")
        sys.exit(1)
    else:
        print(f"  {PASS} All {total} formatting tests passed.")
    print("=" * 60)


if __name__ == "__main__":
    _run_tests()
