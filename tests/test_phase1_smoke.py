"""
Phase 1 Smoke Test — casper-mcp-py
===================================
Validates the scaffolding before any tool logic is implemented:

  1. Imports resolve (mcp, aiohttp, pydantic, python-dotenv all installed).
  2. ServerConfig initialises correctly from env vars.
  3. Missing API key produces a SystemExit with an actionable error.
  4. Network derivation properties are correct for both networks.

Run:
    python3 tests/test_phase1_smoke.py

Expected output (all green):
    [PASS] mcp importable
    [PASS] aiohttp importable
    [PASS] pydantic importable
    [PASS] dotenv importable
    [PASS] ServerConfig: testnet URL correct
    [PASS] ServerConfig: mainnet URL correct
    [PASS] ServerConfig: chain name correct (testnet)
    [PASS] ServerConfig: chain name correct (mainnet)
    [PASS] ServerConfig: config_dir is workspace-local
    [PASS] ServerConfig: ledger path is workspace-local
    [PASS] missing API key → SystemExit with non-zero code
    [PASS] config singleton set/get round-trip

    12/12 passed
"""

import importlib
import os
import sys
import subprocess
from pathlib import Path

# Ensure project root is on the path when run from any directory.
_HERE = Path(__file__).parent
_PROJECT = _HERE.parent
sys.path.insert(0, str(_PROJECT))

PASS = "\033[92m[PASS]\033[0m"
FAIL = "\033[91m[FAIL]\033[0m"
_results: list[bool] = []


def check(label: str, condition: bool, detail: str = "") -> None:
    """Print a test result line and record the outcome."""
    if condition:
        print(f"{PASS} {label}")
    else:
        print(f"{FAIL} {label}" + (f" — {detail}" if detail else ""))
    _results.append(condition)


# ---------------------------------------------------------------------------
# 1. Import checks
# ---------------------------------------------------------------------------
for pkg, import_path in [
    ("mcp", "mcp"),
    ("aiohttp", "aiohttp"),
    ("pydantic", "pydantic"),
    ("dotenv", "dotenv"),
]:
    try:
        importlib.import_module(import_path)
        check(f"{pkg} importable", True)
    except ImportError as exc:
        check(f"{pkg} importable", False, str(exc))

# ---------------------------------------------------------------------------
# 2. ServerConfig construction
# ---------------------------------------------------------------------------
from utils.config import ServerConfig  # noqa: E402 (after sys.path adjustment)

testnet_cfg = ServerConfig(
    network="testnet",
    api_key="test-key-123",
    project_root=_PROJECT,
)

mainnet_cfg = ServerConfig(
    network="mainnet",
    api_key="live-key-456",
    project_root=_PROJECT,
)

check(
    "ServerConfig: testnet URL correct",
    testnet_cfg.cspr_cloud_base_url == "https://api.testnet.cspr.cloud",
    testnet_cfg.cspr_cloud_base_url,
)
check(
    "ServerConfig: mainnet URL correct",
    mainnet_cfg.cspr_cloud_base_url == "https://api.cspr.cloud",
    mainnet_cfg.cspr_cloud_base_url,
)
check(
    "ServerConfig: chain name correct (testnet)",
    testnet_cfg.chain_name == "casper-test",
    testnet_cfg.chain_name,
)
check(
    "ServerConfig: chain name correct (mainnet)",
    mainnet_cfg.chain_name == "casper",
    mainnet_cfg.chain_name,
)
check(
    "ServerConfig: config_dir is workspace-local",
    str(testnet_cfg.config_dir).startswith(str(_PROJECT)),
    str(testnet_cfg.config_dir),
)
check(
    "ServerConfig: ledger path is workspace-local",
    str(testnet_cfg.ledger_path).startswith(str(_PROJECT)),
    str(testnet_cfg.ledger_path),
)

# ---------------------------------------------------------------------------
# 3. Missing API key → SystemExit from server.py
#    We invoke server.py in a subprocess with a clean env to avoid any .env
#    leaking from the developer's environment.
# ---------------------------------------------------------------------------
clean_env = {k: v for k, v in os.environ.items() if "CSPR" not in k}
result = subprocess.run(
    [sys.executable, str(_PROJECT / "server.py"), "--network", "testnet"],
    env=clean_env,
    capture_output=True,
    text=True,
)
missing_key_exits = result.returncode != 0
missing_key_message = (
    "CSPR_CLOUD_TESTNET_API_KEY" in result.stderr
    or "CSPR_CLOUD_API_KEY" in result.stderr
)
check(
    "missing API key → SystemExit with non-zero code",
    missing_key_exits,
    f"returncode={result.returncode}",
)
check(
    "missing API key → helpful error message",
    missing_key_message,
    repr(result.stderr[:300]),
)

# ---------------------------------------------------------------------------
# 4. Config singleton round-trip
# ---------------------------------------------------------------------------
from utils.config import set_config, get_config  # noqa: E402

# Reset singleton for this test (hack: directly overwrite the module global).
import utils.config as _cfg_module  # noqa: E402
_cfg_module._config = None  # reset for test isolation

set_config(testnet_cfg)
retrieved = get_config()
check(
    "config singleton set/get round-trip",
    retrieved is testnet_cfg,
    "retrieved config is the same object as the one set",
)

# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------
passed = sum(_results)
total = len(_results)
print(f"\n{passed}/{total} passed")
if passed < total:
    sys.exit(1)
