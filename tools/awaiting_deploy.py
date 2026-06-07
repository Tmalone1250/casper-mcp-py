"""
tools/awaiting_deploy.py — Awaiting Deploy Tools
================================================
KinetiFi Casper MCP Server — Python Port

Exposes tools to fetch, create, and approve awaiting deploys (for multi-sig)
on the Casper Network via the CSPR.Cloud REST API.
Ported from C# AwaitingDeployTools.cs.
"""

from __future__ import annotations

import json

from server import mcp
from utils.client import get_rest_client
from utils.formatting import safe_get


@mcp.tool()
async def get_awaiting_deploy(
    deploy_hash: str,
) -> str:
    """
    Get an awaiting deploy by its deploy hash on the Casper Network.
    """
    client = get_rest_client()
    result = await client.get(f"/awaiting-deploys/{deploy_hash}")

    if result is None:
        return f"Awaiting deploy not found: {deploy_hash}"

    # The API might return { "deploy": { ... } } or just { "data": { "deploy": ... } }
    # Or just the deploy object itself if the wrapper varies.
    deploy_data = safe_get(result, "deploy", default=None)
    if not deploy_data:
        data_wrapper = safe_get(result, "data", default=None)
        if isinstance(data_wrapper, dict):
            deploy_data = safe_get(data_wrapper, "deploy", default=data_wrapper)
        else:
            deploy_data = result

    # Check if deploy_data is missing
    if not deploy_data or not isinstance(deploy_data, dict):
        return f"Awaiting deploy not found: {deploy_hash}"

    try:
        # Pretty format the deploy JSON
        deploy_json_str = json.dumps(deploy_data, indent=2)
    except Exception:
        deploy_json_str = str(deploy_data)

    lines = [
        "## Awaiting Deploy",
        f"- **Deploy Hash:** {deploy_hash}",
        "- **Deploy JSON:**",
        "```json",
        deploy_json_str,
        "```",
    ]

    return "\n".join(lines) + "\n"


@mcp.tool()
async def create_awaiting_deploy(
    deploy_json: str,
) -> str:
    """
    Create an awaiting deploy on the Casper Network. Submits a deploy JSON for multi-signature collection.

    Args:
        deploy_json: The deploy JSON string.
    """
    try:
        deploy_obj = json.loads(deploy_json)
    except json.JSONDecodeError:
        return "Failed to create awaiting deploy. Invalid JSON format."

    client = get_rest_client()
    payload = {"deploy": deploy_obj}
    
    result = await client.post("/awaiting-deploys", json_data=payload)

    # API generally returns { "data": true } or { "data": false } on success/failure for creates.
    if result and safe_get(result, "data") is True:
        return "Awaiting deploy created successfully."

    return "Failed to create awaiting deploy."


@mcp.tool()
async def add_awaiting_deploy_approval(
    deploy_hash: str,
    signer: str,
    signature: str,
) -> str:
    """
    Add an approval (signature) to an awaiting deploy on the Casper Network.

    Args:
        deploy_hash: The deploy hash.
        signer:      The signer's public key.
        signature:   The signature.
    """
    client = get_rest_client()
    payload = {
        "signer": signer,
        "signature": signature,
    }

    result = await client.post(f"/awaiting-deploys/{deploy_hash}/approvals", json_data=payload)

    if result and safe_get(result, "data") is True:
        return f"Approval added successfully to deploy: {deploy_hash}"

    return f"Failed to add approval to deploy: {deploy_hash}"
