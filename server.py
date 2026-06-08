"""
Casper MCP Server (Python Port)
================================
KinetiFi Agentic Orchestrator — Casper Buildathon 2026

Entry point for the native Python MCP server. Initialises either stdio
(default, local IDE use) or HTTP transport based on CLI flags.

Architecture rules (enforced by .ai_rules):
  - Async-first: every I/O call uses asyncio / aiohttp — no blocking.
  - Strict typing: every tool arg is validated via pydantic.
  - Native Python: no C#-style DI containers or service-locator patterns.
  - KinetiFi "Deltas": tools return targeted diffs, not full JSON dumps.

Configuration is loaded from a .env file in the project workspace.
The server will refuse to start with a clear error if required env vars
are missing, rather than silently defaulting to dummy values.

Usage (stdio — for MCP clients like Cursor, Claude Desktop, VS Code):
    python3 server.py

Usage (explicit flags):
    python3 server.py --network testnet
    python3 server.py --network mainnet
    python3 server.py --enable-writes --key-path config/secret_key.pem
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path

# ---------------------------------------------------------------------------
# Bootstrap: load .env before any other import that might read env vars.
# dotenv is intentionally loaded here so the entire server uses a single
# consistent configuration source.
# ---------------------------------------------------------------------------
from dotenv import load_dotenv

# Always look for .env relative to this file's directory (the project root).
_PROJECT_ROOT = Path(__file__).parent.resolve()
_DOTENV_PATH = _PROJECT_ROOT / ".env"
load_dotenv(_DOTENV_PATH, override=False)  # override=False: real env wins


# ---------------------------------------------------------------------------
# Critical fix: alias sys.modules['server'] → this module (__main__ when run
# as `python server.py`).  Tool files do `from server import mcp`, which
# would otherwise re-import server.py as a *new* module named "server",
# creating an orphan FastMCP instance with no tools served.
# ---------------------------------------------------------------------------
import sys as _sys
_sys.modules.setdefault("server", _sys.modules[__name__])


# ---------------------------------------------------------------------------
# Now import MCP SDK and tool registrations.  All tool modules self-register
# via the @mcp.tool() decorator when imported; we just need to import them.
# ---------------------------------------------------------------------------
from mcp.server.fastmcp import FastMCP


# The config singleton is imported first so every tool can read options.
from utils.config import ServerConfig


# ---------------------------------------------------------------------------
# Lifespan context manager — runs at server startup/shutdown.
# The import of close_rest_client is deferred so this module can be loaded
# before utils.client is imported (avoids circular-import during testing).
# ---------------------------------------------------------------------------
@asynccontextmanager
async def _lifespan(_server: "FastMCP"):  # type: ignore[name-defined]
    """No-op on startup; cleanly drain the aiohttp session on shutdown."""
    yield
    # Shutdown: close the REST client's aiohttp session if it was opened.
    try:
        from utils.client import close_rest_client  # pylint: disable=import-outside-toplevel
        await close_rest_client()
    except ImportError:
        pass  # utils.client not yet loaded (e.g., early test exit)


# ---------------------------------------------------------------------------
# Build the FastMCP server instance.  A descriptive name surfaces in every
# MCP client's "installed servers" UI and in protocol negotiation.
# ---------------------------------------------------------------------------
mcp = FastMCP(
    name="casper-mcp-py",
    instructions=(
        "You are connected to the Casper Network MCP server (Python edition). "
        "Use the available tools to query accounts, blocks, deploys, validators, "
        "contracts, tokens, NFTs, and DEX data. "
        "All balances are returned in CSPR (not motes) for readability. "
        "When querying write tools (BuildTransfer*, SignAndSubmit*), ensure the "
        "user has explicitly confirmed the intent and amount before proceeding."
    ),
    lifespan=_lifespan,
)


def _parse_args() -> argparse.Namespace:
    """Parse command-line arguments, providing defaults from environment."""
    parser = argparse.ArgumentParser(
        prog="casper-mcp-py",
        description="KinetiFi Casper MCP Server (Python edition)",
    )
    parser.add_argument(
        "--network",
        choices=["mainnet", "testnet"],
        default=None,
        help=(
            "Casper network to connect to. "
            "Overrides CASPER_MCP_NETWORK env var. "
            "(default: testnet)"
        ),
    )
    parser.add_argument(
        "--enable-writes",
        action="store_true",
        default=False,
        help=(
            "Enable local transaction-building and signing tools. "
            "Requires --key-path. Only valid in stdio mode."
        ),
    )
    parser.add_argument(
        "--key-path",
        type=str,
        default=None,
        help="Path to Ed25519 or secp256k1 PEM secret key for the local signer.",
    )
    parser.add_argument(
        "--key-algo",
        choices=["ed25519", "secp256k1"],
        default="ed25519",
        help="Key algorithm for the local signer. (default: ed25519)",
    )
    parser.add_argument(
        "--policy-path",
        type=str,
        default=None,
        help=(
            "Path to write-policy JSON file. "
            "(default: <project-root>/config/policy.json)"
        ),
    )
    return parser.parse_args()


def _build_config(args: argparse.Namespace) -> ServerConfig:
    """
    Resolve the final ServerConfig by merging CLI args, env vars, and
    safe defaults. CLI args take precedence over env vars; env vars take
    precedence over defaults.

    Raises SystemExit with a clear message if required config is absent.
    """
    # ------------------------------------------------------------------ #
    # Network resolution                                                   #
    # ------------------------------------------------------------------ #
    network = (
        args.network
        or os.getenv("CASPER_MCP_NETWORK", "").strip()
        or "testnet"
    ).lower()

    if network not in ("mainnet", "testnet"):
        print(
            f"[casper-mcp] ERROR: Invalid network '{network}'. "
            "Must be 'mainnet' or 'testnet'.",
            file=sys.stderr,
        )
        sys.exit(1)

    # ------------------------------------------------------------------ #
    # API key resolution                                                   #
    # ------------------------------------------------------------------ #
    # Use network-specific key first, then the generic key.
    if network == "testnet":
        api_key = (
            os.getenv("CSPR_CLOUD_TESTNET_API_KEY", "").strip()
            or os.getenv("CSPR_CLOUD_API_KEY", "").strip()
        )
        key_env_hint = "CSPR_CLOUD_TESTNET_API_KEY (or CSPR_CLOUD_API_KEY)"
    else:
        api_key = (
            os.getenv("CSPR_CLOUD_API_KEY", "").strip()
            or os.getenv("CSPR_CLOUD_TESTNET_API_KEY", "").strip()
        )
        key_env_hint = "CSPR_CLOUD_API_KEY"

    if not api_key:
        print(
            f"\n[casper-mcp] ERROR: CSPR.Cloud API key is required.\n"
            f"  Missing environment variable: {key_env_hint}\n\n"
            f"  Steps to fix:\n"
            f"    1. Copy .env.example to .env inside the project root:\n"
            f"         cp {_PROJECT_ROOT}/.env.example {_PROJECT_ROOT}/.env\n"
            f"    2. Open .env and paste your CSPR.Cloud API key.\n"
            f"    3. Get a free key at https://cspr.cloud\n",
            file=sys.stderr,
        )
        sys.exit(1)

    # ------------------------------------------------------------------ #
    # Write-mode config                                                    #
    # ------------------------------------------------------------------ #
    writes_enabled = (
        args.enable_writes
        or os.getenv("CASPER_MCP_ENABLE_WRITES", "").lower() in ("1", "true")
    )

    key_path: Path | None = None
    if writes_enabled:
        raw_key_path = (
            args.key_path
            or os.getenv("CASPER_MCP_KEY_PATH", "").strip()
        )
        if not raw_key_path:
            print(
                "[casper-mcp] ERROR: --enable-writes requires a key file.\n"
                "  Provide --key-path <path> or set CASPER_MCP_KEY_PATH.",
                file=sys.stderr,
            )
            sys.exit(1)
        key_path = Path(raw_key_path).resolve()
        if not key_path.exists():
            print(
                f"[casper-mcp] ERROR: Key file not found: {key_path}",
                file=sys.stderr,
            )
            sys.exit(1)

    policy_path: Path = (
        Path(args.policy_path).resolve()
        if args.policy_path
        else _PROJECT_ROOT / "config" / "policy.json"
    )

    key_algo: str = (
        args.key_algo
        or os.getenv("CASPER_MCP_KEY_ALGO", "ed25519").strip().lower()
    )

    return ServerConfig(
        network=network,
        api_key=api_key,
        writes_enabled=writes_enabled,
        key_path=key_path,
        key_algo=key_algo,
        policy_path=policy_path,
        project_root=_PROJECT_ROOT,
    )


async def _main() -> None:
    args = _parse_args()
    config = _build_config(args)

    # ------------------------------------------------------------------ #
    # Inject config into the singleton BEFORE importing any tool module.  #
    # Tools call utils.config.get_config() at decoration time, so the     #
    # singleton must exist first.                                          #
    # ------------------------------------------------------------------ #
    from utils.config import set_config  # pylint: disable=import-outside-toplevel
    set_config(config)

    # ------------------------------------------------------------------ #
    # Late-import tool modules — each import triggers @mcp.tool()         #
    # registration on the shared FastMCP `mcp` instance.                  #
    # ------------------------------------------------------------------ #
    # pylint: disable=import-outside-toplevel

    # Read-only tools — always registered.
    import tools.network                  # noqa: F401
    import tools.account                  # noqa: F401
    import tools.block                    # noqa: F401
    import tools.deploy                   # noqa: F401
    import tools.validator                # noqa: F401
    import tools.contract                 # noqa: F401
    import tools.cspr_name                # noqa: F401
    import tools.token                    # noqa: F401
    import tools.nft                      # noqa: F401
    import tools.transfer                 # noqa: F401
    import tools.currency                 # noqa: F401
    import tools.ft_rate                  # noqa: F401
    import tools.dex                      # noqa: F401
    import tools.bidder                   # noqa: F401
    import tools.centralized_account      # noqa: F401
    import tools.awaiting_deploy          # noqa: F401

    # Write tools — stdio-only, only registered when --enable-writes is set.
    if config.writes_enabled:
        import tools.transaction_build    # noqa: F401
        import tools.transaction_sign     # noqa: F401
        import tools.execute_swap         # noqa: F401
        import tools.execute_transaction  # noqa: F401
        print(
            f"[casper-mcp] Signer ENABLED | "
            f"network={config.network} | "
            f"algo={config.key_algo}",
            file=sys.stderr,
        )

    print(
        f"[casper-mcp] Starting stdio server | "
        f"network={config.network} | "
        f"writes={'on' if config.writes_enabled else 'off'}",
        file=sys.stderr,
    )

    # Run via stdio transport (default for local MCP client integration).
    await mcp.run_stdio_async()


if __name__ == "__main__":
    asyncio.run(_main())
