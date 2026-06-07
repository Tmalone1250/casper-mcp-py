#!/usr/bin/env bash
# ==============================================================================
# setup.sh — One-shot environment setup for casper-mcp-py
# ==============================================================================
# Creates a .venv, installs all dependencies in the correct order to work
# around pycspr's blake3<0.5.0 constraint on Python 3.14 systems without Rust.
#
# Usage:
#   bash setup.sh
#   source .venv/bin/activate  (optional — activates the venv for development)
# ==============================================================================
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="${PROJECT_DIR}/.venv"
PY="${VENV_DIR}/bin/python3"
PIP="${VENV_DIR}/bin/pip"

echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  casper-mcp-py — Environment Setup"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

# 1. Create virtual environment
if [ ! -d "${VENV_DIR}" ]; then
    echo "[1/5] Creating virtual environment..."
    python3 -m venv "${VENV_DIR}"
else
    echo "[1/5] Virtual environment already exists — skipping."
fi

# 2. Upgrade pip/setuptools silently
echo "[2/5] Upgrading pip..."
"${PIP}" install --quiet --upgrade pip setuptools wheel

# 3. Install blake3 first (pre-built wheel, avoids Rust requirement)
echo "[3/5] Installing blake3 (pre-built wheel, Python 3.14 compatible)..."
"${PIP}" install --quiet "blake3>=1.0.0"

# 4. Install pycspr without letting pip re-resolve blake3 to a Rust-required version
echo "[4/5] Installing pycspr (--no-deps, blake3 already satisfied)..."
"${PIP}" install --quiet --no-deps "pycspr>=0.11.0"

# 5. Install all remaining dependencies
echo "[5/5] Installing remaining dependencies..."
"${PIP}" install --quiet \
    "mcp[cli]>=1.3.0" \
    "aiohttp>=3.9.0" \
    "aiohttp-retry>=2.8.0" \
    "pydantic>=2.6.0" \
    "pydantic-settings>=2.2.0" \
    "python-dotenv>=1.0.0" \
    "pytest>=8.0.0" \
    "pytest-asyncio>=0.23.0"

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  ✓ Setup complete!"
echo ""
echo "  Next steps:"
echo "    1. Copy .env.example to .env and add your CSPR.Cloud API key:"
echo "         cp .env.example .env"
echo "    2. Run the Phase 1 smoke test to verify the install:"
echo "         .venv/bin/python3 tests/test_phase1_smoke.py"
echo "    3. Start the MCP server (testnet, read-only):"
echo "         .venv/bin/python3 server.py"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
