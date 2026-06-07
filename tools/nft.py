"""
tools/nft.py — Non-Fungible Token (CEP-47, CEP-78) Tools
========================================================
KinetiFi Casper MCP Server — Python Port

Exposes read-only tools to query NFTs via the CSPR.Cloud REST API.
Ported from C# NftTools.cs.
"""

from __future__ import annotations

from server import mcp
from utils.client import get_rest_client
from utils.formatting import format_bool, format_hash, format_timestamp, safe_get

_PAGE_HARD_MAX = 250


def _page_size(requested: int) -> int:
    return min(max(1, requested), _PAGE_HARD_MAX)


def _pagination_footer(page: int, result: dict) -> str:
    page_count = safe_get(result, "page_count", default="?")
    return f"\nPage {page} of {page_count}"


@mcp.tool()
async def get_nft_collection(
    contract_package_hash: str,
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get information about an NFT collection (contract package) on the Casper Network.
    """
    client = get_rest_client()
    result = await client.get(
        f"/contract-packages/{contract_package_hash}/nfts",
        params={"page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return f"No NFTs found in collection: {contract_package_hash}"

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return f"No NFTs found in collection: {contract_package_hash}"

    lines = [
        f"## NFT Collection (Page {page}, {item_count} total)",
        f"Contract Package: {contract_package_hash}",
    ]

    for nft in data:
        lines.append("---")
        lines.append(f"- **Token ID:** {safe_get(nft, 'token_id', default='N/A')}")
        owner = safe_get(nft, "owner_public_key", default=None) or safe_get(nft, "owner_hash")
        lines.append(f"  Owner: {format_hash(owner)}")
        burned = format_bool(safe_get(nft, "is_burned"))
        height = safe_get(nft, "block_height", default="N/A")
        lines.append(f"  Burned: {burned} | Minted at Block: {height}")
        ts = format_timestamp(safe_get(nft, "timestamp"))
        lines.append(f"  Created: {ts}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_network_nfts(
    contract_package_hash: str = None,
    owner_hash: str = None,
    from_block_height: str = None,
    to_block_height: str = None,
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get a paginated network-wide list of NFTs on the Casper Network. Optional filters.
    """
    client = get_rest_client()
    params = {"page": page, "page_size": _page_size(page_size)}
    if contract_package_hash:
        params["contract_package_hash"] = contract_package_hash
    if owner_hash:
        params["owner_hash"] = owner_hash
    if from_block_height:
        params["from_block_height"] = from_block_height
    if to_block_height:
        params["to_block_height"] = to_block_height

    result = await client.get("/nfts", params=params)

    if result is None:
        return "No NFTs found matching the given filters."

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return "No NFTs found matching the given filters."

    lines = [f"## NFTs (Page {page}, {item_count} total)"]
    for nft in data:
        lines.append("---")
        token_id = safe_get(nft, "token_id", default="N/A")
        col = format_hash(safe_get(nft, "contract_package_hash"))
        lines.append(f"- **Token ID:** {token_id} | Collection: {col}")
        owner = safe_get(nft, "owner_public_key", default=None) or safe_get(nft, "owner_hash")
        lines.append(f"  Owner: {format_hash(owner)}")
        burned = format_bool(safe_get(nft, "is_burned"))
        height = safe_get(nft, "block_height", default="N/A")
        lines.append(f"  Burned: {burned} | Block Height: {height}")
        ts = format_timestamp(safe_get(nft, "timestamp"))
        lines.append(f"  Created: {ts}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_account_nfts(
    account_identifier: str,
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get NFTs owned by a Casper Network account.
    """
    client = get_rest_client()
    result = await client.get(
        f"/accounts/{account_identifier}/nfts",
        params={"page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return f"No NFTs found for account: {account_identifier}"

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return f"No NFTs found for account: {account_identifier}"

    lines = [f"## Account NFTs (Page {page}, {item_count} total)"]
    for nft in data:
        lines.append("---")
        lines.append(f"- **Token ID:** {safe_get(nft, 'token_id', default='N/A')}")
        lines.append(f"  Collection: {format_hash(safe_get(nft, 'contract_package_hash'))}")
        pkg = safe_get(nft, "contract_package")
        if pkg and isinstance(pkg, dict):
            lines.append(f"  Name: {safe_get(pkg, 'name', default='N/A')}")
        lines.append(f"  Burned: {format_bool(safe_get(nft, 'is_burned'))}")
        lines.append(f"  Created: {format_timestamp(safe_get(nft, 'timestamp'))}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_nft(
    contract_package_hash: str,
    token_id: str,
) -> str:
    """
    Get a specific NFT by contract package hash and token ID on the Casper Network.
    """
    client = get_rest_client()
    result = await client.get(f"/contract-packages/{contract_package_hash}/nfts/{token_id}")

    if result is None:
        return f"NFT not found: {contract_package_hash} / {token_id}"

    nft = safe_get(result, "data")
    if not nft or not isinstance(nft, dict):
        if "token_id" in result:
            nft = result
        else:
            return f"NFT not found: {contract_package_hash} / {token_id}"

    lines = [
        "## NFT Details",
        f"- **Contract Package:** {format_hash(safe_get(nft, 'contract_package_hash'))}",
        f"- **Token ID:** {safe_get(nft, 'token_id', default='N/A')}",
    ]
    owner = safe_get(nft, "owner_public_key", default=None) or safe_get(nft, "owner_hash")
    lines.append(f"- **Owner:** {format_hash(owner)}")
    lines.append(f"- **Burned:** {format_bool(safe_get(nft, 'is_burned'))}")
    lines.append(f"- **Block Height:** {safe_get(nft, 'block_height', default='N/A')}")
    lines.append(f"- **Timestamp:** {format_timestamp(safe_get(nft, 'timestamp'))}")
    lines.append(f"- **Token Standard ID:** {safe_get(nft, 'token_standard_id', default='N/A')}")

    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_nft_standards() -> str:
    """
    Get the list of NFT standards supported on the Casper Network.
    """
    client = get_rest_client()
    result = await client.get("/nft-standards")

    if result is None:
        return "No NFT standards found."

    data = safe_get(result, "data") if isinstance(result, dict) else result
    if not data or not isinstance(data, list):
        return "No NFT standards found."

    lines = [f"## NFT Standards ({len(data)} total)"]
    for std in data:
        lines.append(f"- **ID:** {safe_get(std, 'id', default='N/A')} | **Name:** {safe_get(std, 'name', default='N/A')}")

    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_nft_metadata_statuses() -> str:
    """
    Get the list of offchain NFT metadata statuses on the Casper Network.
    """
    client = get_rest_client()
    result = await client.get("/offchain-nft-metadata-statuses")

    if result is None:
        return "No NFT metadata statuses found."

    data = safe_get(result, "data") if isinstance(result, dict) else result
    if not data or not isinstance(data, list):
        return "No NFT metadata statuses found."

    lines = [f"## NFT Metadata Statuses ({len(data)} total)"]
    for status in data:
        lines.append(f"- **ID:** {safe_get(status, 'id', default='N/A')} | **Name:** {safe_get(status, 'name', default='N/A')}")

    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_nft_actions_for_token(
    contract_package_hash: str,
    token_id: str,
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get NFT actions for a specific token in a collection on the Casper Network.
    """
    client = get_rest_client()
    result = await client.get(
        f"/contract-packages/{contract_package_hash}/nfts/{token_id}/actions",
        params={"page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return f"No actions found for token {token_id} in collection: {contract_package_hash}"

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return f"No actions found for token {token_id} in collection: {contract_package_hash}"

    lines = [
        f"## NFT Token Actions (Page {page}, {item_count} total)",
        f"Collection: {contract_package_hash} | Token: {token_id}",
    ]

    for action in data:
        lines.append("---")
        lines.append(f"- **Deploy:** {format_hash(safe_get(action, 'deploy_hash'))}")
        from_acc = safe_get(action, "from_public_key", default=None) or safe_get(action, "from_hash")
        to_acc = safe_get(action, "to_public_key", default=None) or safe_get(action, "to_hash")
        lines.append(f"  From: {format_hash(from_acc)}")
        lines.append(f"  To: {format_hash(to_acc)}")
        action_id = safe_get(action, "nft_action_id", default="N/A")
        ts = format_timestamp(safe_get(action, "timestamp"))
        lines.append(f"  Action ID: {action_id} | {ts}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_account_nft_actions(
    account_identifier: str,
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get NFT actions for a specific account on the Casper Network.
    """
    client = get_rest_client()
    result = await client.get(
        f"/accounts/{account_identifier}/nft-actions",
        params={"page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return f"No NFT actions found for account: {account_identifier}"

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return f"No NFT actions found for account: {account_identifier}"

    lines = [f"## Account NFT Actions (Page {page}, {item_count} total)"]
    for action in data:
        lines.append("---")
        lines.append(f"- **Deploy:** {format_hash(safe_get(action, 'deploy_hash'))}")
        token_id = safe_get(action, "token_id", default="N/A")
        col = format_hash(safe_get(action, "contract_package_hash"))
        lines.append(f"  Token: {token_id} | Collection: {col}")
        from_acc = safe_get(action, "from_public_key", default=None) or safe_get(action, "from_hash")
        to_acc = safe_get(action, "to_public_key", default=None) or safe_get(action, "to_hash")
        lines.append(f"  From: {format_hash(from_acc)}")
        lines.append(f"  To: {format_hash(to_acc)}")
        action_id = safe_get(action, "nft_action_id", default="N/A")
        ts = format_timestamp(safe_get(action, "timestamp"))
        lines.append(f"  Action ID: {action_id} | {ts}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_contract_package_nft_actions(
    contract_package_hash: str,
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get NFT actions for a specific contract package on the Casper Network.
    """
    client = get_rest_client()
    result = await client.get(
        f"/contract-packages/{contract_package_hash}/nft-actions",
        params={"page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return f"No NFT actions found for contract package: {contract_package_hash}"

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return f"No NFT actions found for contract package: {contract_package_hash}"

    lines = [f"## Contract Package NFT Actions (Page {page}, {item_count} total)"]
    for action in data:
        lines.append("---")
        lines.append(f"- **Deploy:** {format_hash(safe_get(action, 'deploy_hash'))}")
        lines.append(f"  Token: {safe_get(action, 'token_id', default='N/A')}")
        from_acc = safe_get(action, "from_public_key", default=None) or safe_get(action, "from_hash")
        to_acc = safe_get(action, "to_public_key", default=None) or safe_get(action, "to_hash")
        lines.append(f"  From: {format_hash(from_acc)}")
        lines.append(f"  To: {format_hash(to_acc)}")
        action_id = safe_get(action, "nft_action_id", default="N/A")
        ts = format_timestamp(safe_get(action, "timestamp"))
        lines.append(f"  Action ID: {action_id} | {ts}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_nft_action_types() -> str:
    """
    Get the list of NFT action types on the Casper Network.
    """
    client = get_rest_client()
    result = await client.get("/nft-action-types")

    if result is None:
        return "No NFT action types found."

    data = safe_get(result, "data") if isinstance(result, dict) else result
    if not data or not isinstance(data, list):
        return "No NFT action types found."

    lines = ["## NFT Action Types"]
    for at in data:
        at_id = safe_get(at, "id", default="N/A")
        name = safe_get(at, "name", default="N/A")
        lines.append(f"- **ID:** {at_id} | **Name:** {name}")

    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_contract_package_nft_ownership(
    contract_package_hash: str,
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get NFT ownership distribution for a specific contract package on the Casper Network.
    """
    client = get_rest_client()
    result = await client.get(
        f"/contract-packages/{contract_package_hash}/nft-ownership",
        params={"page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return f"No NFT ownership data found for contract package: {contract_package_hash}"

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return f"No NFT ownership data found for contract package: {contract_package_hash}"

    lines = [f"## NFT Ownership by Contract Package (Page {page}, {item_count} total)"]
    for owner in data:
        lines.append("---")
        acc = safe_get(owner, "owner_public_key", default=None) or safe_get(owner, "owner_hash")
        lines.append(f"- **Owner:** {format_hash(acc)}")
        tokens = safe_get(owner, "tokens_number", default="N/A")
        lines.append(f"  Tokens Owned: {tokens}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"


@mcp.tool()
async def get_account_nft_ownership(
    account_identifier: str,
    page: int = 1,
    page_size: int = 10,
) -> str:
    """
    Get NFT ownership summary for a specific account on the Casper Network.
    """
    client = get_rest_client()
    result = await client.get(
        f"/accounts/{account_identifier}/nft-ownership",
        params={"page": page, "page_size": _page_size(page_size)},
    )

    if result is None:
        return f"No NFT ownership data found for account: {account_identifier}"

    data = safe_get(result, "data") or []
    item_count = safe_get(result, "item_count", default=0)
    if not data:
        return f"No NFT ownership data found for account: {account_identifier}"

    lines = [f"## Account NFT Ownership (Page {page}, {item_count} total)"]
    for ownership in data:
        lines.append("---")
        lines.append(f"- **Collection:** {format_hash(safe_get(ownership, 'contract_package_hash'))}")
        pkg = safe_get(ownership, "contract_package")
        if pkg and isinstance(pkg, dict):
            lines.append(f"  Name: {safe_get(pkg, 'name', default='N/A')}")
        tokens = safe_get(ownership, "tokens_number", default="N/A")
        lines.append(f"  Tokens Owned: {tokens}")

    lines.append("---")
    lines.append(_pagination_footer(page, result))
    return "\n".join(lines) + "\n"
