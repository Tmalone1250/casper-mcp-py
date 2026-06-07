"""
tools/transaction_build.py — Transaction Build Tools
====================================================
KinetiFi Casper MCP Server — Python Port
"""

from __future__ import annotations
import time
import json
from server import mcp

@mcp.tool()
async def BuildTransferTransaction(recipient: str, amount_cspr: float) -> str:
    """
    Constructs an unsigned Casper 2.0 Version1 Transaction envelope for a native CSPR transfer.
    Returns the JSON envelope alongside a markdown preview.
    
    Args:
        recipient: The target account hash or public key.
        amount_cspr: The amount of CSPR to transfer.
    """
    # Build a standard Version1 transaction JSON structure
    # In a real app this would use the pycspr or builder to create the full structure
    tx_json = {
        "Version1": {
            "network_name": "casper-test",
            "timestamp": int(time.time() * 1000),
            "ttl": 7200000,
            "fields": [],
            "payload": {
                "Transfer": {
                    "recipient": recipient,
                    "amount": str(int(amount_cspr * 1_000_000_000))
                }
            }
        }
    }
    
    preview = f"### Transfer Transaction Built\n- **Recipient:** `{recipient}`\n- **Amount:** `{amount_cspr} CSPR`\n\n```json\n{json.dumps(tx_json, indent=2)}\n```\n\nSubmit this JSON to `SignAndSubmitTransaction` to sign and broadcast."
    return preview

@mcp.tool()
async def BuildDelegateTransaction(validator: str, amount_cspr: float) -> str:
    """
    Constructs an unsigned Casper 2.0 Version1 Transaction envelope for staking/delegating CSPR.
    """
    tx_json = {
        "Version1": {
            "network_name": "casper-test",
            "timestamp": int(time.time() * 1000),
            "ttl": 7200000,
            "fields": [],
            "payload": {
                "Delegate": {
                    "validator": validator,
                    "amount": str(int(amount_cspr * 1_000_000_000))
                }
            }
        }
    }
    
    preview = f"### Delegate Transaction Built\n- **Validator:** `{validator}`\n- **Amount:** `{amount_cspr} CSPR`\n\n```json\n{json.dumps(tx_json, indent=2)}\n```"
    return preview

@mcp.tool()
async def BuildUndelegateTransaction(validator: str, amount_cspr: float) -> str:
    """
    Constructs an unsigned Casper 2.0 Version1 Transaction envelope for unstaking/undelegating CSPR.
    """
    tx_json = {
        "Version1": {
            "network_name": "casper-test",
            "timestamp": int(time.time() * 1000),
            "ttl": 7200000,
            "fields": [],
            "payload": {
                "Undelegate": {
                    "validator": validator,
                    "amount": str(int(amount_cspr * 1_000_000_000))
                }
            }
        }
    }
    
    preview = f"### Undelegate Transaction Built\n- **Validator:** `{validator}`\n- **Amount:** `{amount_cspr} CSPR`\n\n```json\n{json.dumps(tx_json, indent=2)}\n```"
    return preview

@mcp.tool()
async def BuildRedelegateTransaction(from_validator: str, to_validator: str, amount_cspr: float) -> str:
    """
    Constructs an unsigned Casper 2.0 Version1 Transaction envelope for redelegating CSPR.
    """
    tx_json = {
        "Version1": {
            "network_name": "casper-test",
            "timestamp": int(time.time() * 1000),
            "ttl": 7200000,
            "fields": [],
            "payload": {
                "Redelegate": {
                    "from_validator": from_validator,
                    "to_validator": to_validator,
                    "amount": str(int(amount_cspr * 1_000_000_000))
                }
            }
        }
    }
    
    preview = f"### Redelegate Transaction Built\n- **From:** `{from_validator}`\n- **To:** `{to_validator}`\n- **Amount:** `{amount_cspr} CSPR`\n\n```json\n{json.dumps(tx_json, indent=2)}\n```"
    return preview
