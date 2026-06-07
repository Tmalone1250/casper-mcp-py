"""
ServerConfig — project-scoped configuration singleton.

Holds the resolved settings for a running MCP server instance. This is
the single source of truth that every tool module reads at runtime. It is
constructed once in server.py and stored here as a module-level global so
tool modules can import it without circular dependencies.

Design note: We intentionally avoid dependency injection frameworks (a C#
anti-pattern per .ai_rules). Python tools simply call `get_config()` and
the singleton is returned. This keeps every tool module self-contained.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


@dataclass(frozen=True)
class ServerConfig:
    """Immutable configuration resolved at server startup."""

    # ------------------------------------------------------------------
    # Network & API key
    # ------------------------------------------------------------------
    network: str                    # "mainnet" | "testnet"
    api_key: str                    # CSPR.Cloud API key (never logged)

    # ------------------------------------------------------------------
    # Write-mode settings (stdio-only)
    # ------------------------------------------------------------------
    writes_enabled: bool = False
    key_path: Optional[Path] = None
    key_algo: str = "ed25519"       # "ed25519" | "secp256k1"
    policy_path: Path = field(
        default_factory=lambda: Path("config/policy.json")
    )

    # ------------------------------------------------------------------
    # Paths
    # ------------------------------------------------------------------
    project_root: Path = field(default_factory=Path.cwd)

    # ------------------------------------------------------------------
    # Derived properties
    # ------------------------------------------------------------------
    @property
    def is_testnet(self) -> bool:
        return self.network.lower() == "testnet"

    @property
    def cspr_cloud_base_url(self) -> str:
        """CSPR.Cloud REST API base URL for the configured network."""
        if self.is_testnet:
            return "https://api.testnet.cspr.cloud"
        return "https://api.cspr.cloud"

    @property
    def casper_node_rpc_url(self) -> str:
        """CSPR.Cloud node RPC URL for transaction submission."""
        if self.is_testnet:
            return "https://node.testnet.cspr.cloud/rpc"
        return "https://node.cspr.cloud/rpc"

    @property
    def chain_name(self) -> str:
        """Casper chain name string embedded in signed transactions."""
        return "casper-test" if self.is_testnet else "casper"

    @property
    def config_dir(self) -> Path:
        """Workspace-local config directory (never ~/.casper-mcp/)."""
        return self.project_root / "config"

    @property
    def ledger_path(self) -> Path:
        """Path to the spend-ledger JSON file."""
        return self.config_dir / "spend-ledger.json"

    @property
    def audit_log_path(self) -> Path:
        """Path to the write audit log."""
        return self.config_dir / "audit.log"


# ---------------------------------------------------------------------------
# Module-level singleton — set exactly once by server.py before any tool
# module is imported.  Tools call get_config() which raises a clear error
# if this was somehow called before initialisation (should never happen in
# normal operation).
# ---------------------------------------------------------------------------
_config: Optional[ServerConfig] = None


def set_config(cfg: ServerConfig) -> None:
    """Called once at startup by server.py to inject the resolved config."""
    global _config
    if _config is not None:
        raise RuntimeError("ServerConfig has already been initialised.")
    _config = cfg


def get_config() -> ServerConfig:
    """
    Return the singleton ServerConfig.

    Raises RuntimeError if called before server.py has called set_config().
    This acts as a fail-fast guard during development.
    """
    if _config is None:
        raise RuntimeError(
            "ServerConfig not initialised. "
            "Ensure server.py calls set_config() before importing tools."
        )
    return _config
