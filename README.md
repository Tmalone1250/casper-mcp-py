# Casper MCP Server (Python Port)

This project is a native Python Model Context Protocol (MCP) server for interacting with the Casper Network. It serves as an open-source tool for the Casper ecosystem, enabling AI models and autonomous agents to explore network data and craft Casper 2.0 transactions locally. 

This project was built during the Casper Network Buildathon 2026.

## Features

### Read-Only Tools (Safe & Stateless)
The MCP server offers 18 distinct read-only tools to safely query network state utilizing the high-performance CSPR.Cloud REST API. Supported query domains include:
- **Network & Status**: Node peering, metrics, protocol versions
- **Accounts**: CSPR balances, staking positions, metadata
- **Blocks & Deploys**: Raw transactions, block headers, state roots
- **Validators**: Staking pools, bid logic, rewards
- **Contracts**: Wasm executions, deployed smart contracts
- **Tokens & NFTs**: CEP-18, CEP-78 metadata, balances, supply tracking
- **DEX & Rates**: AMM pools, liquidity, FT conversion rates

### Stdio-Only Write Engine (Casper 2.0)
To facilitate secure, un-sandboxed transaction creation, the server includes an isolated local Write Engine.
**Important Security Constraints:**
- The Write Engine tools are **only** accessible via standard I/O (stdio). They cannot be exposed over HTTP.
- Enabled strictly by passing `--enable-writes` and a `--key-path` during initialization.
- Features a localized, standalone **Casper20Serializer** isolated from `pycspr` limitations, securely computing required `Version1` body hashes.
- Controlled by a flexible `WritePolicy` dictating caps, velocities, and network locks (defaulting to Testnet exclusively).

## Tools

*   `BuildTransferTransaction(recipient, amount_cspr)`
*   `BuildDelegateTransaction(validator, amount_cspr)`
*   `BuildUndelegateTransaction(validator, amount_cspr)`
*   `BuildRedelegateTransaction(from_validator, to_validator, amount_cspr)`
*   `SignAndSubmitTransaction(unsigned_transaction_json_str)`
*   ... along with 18 Read-Only tools corresponding to Casper blockchain features.

## Setup & Execution

### Prerequisites
- Python 3.10+
- `uv` (recommended) or `pip` for dependency management

### Installation
Clone this repository and set up the local environment:

```bash
git clone https://github.com/casper-ecosystem/casper-mcp-py.git
cd casper-mcp-py

# Create a virtual environment and install requirements
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Configuration
Create a `.env` file referencing your CSPR.Cloud API keys. You can utilize the provided template:
```bash
cp .env.example .env
```

### Running the Server
For typical read-only use within an MCP client (such as Cursor or Claude Desktop), attach it as a `stdio` server:

```bash
python3 server.py --network testnet
```

To enable transaction generation and signing (requires a local Ed25519 or SECP256K1 PEM key file):

```bash
python3 server.py --network testnet --enable-writes --key-path /path/to/secret.pem
```

## Architecture Notes
- **Async-First**: Built utilizing `aiohttp` and standard `asyncio` loop handling. Every tool delegates block-less async calls.
- **Fail-Closed Policy Engine**: `utils/signer.py` aggressively catches malformed transaction intent requests, blocking potential drains or unbounded loops.
- **Casper20Serializer**: Developed specifically to bridge the serialization gap in existing standard library tooling for `Version1` payload intents. It hashes and manages the transaction intent natively without exposing private key materials.

## License
Open-Source.
