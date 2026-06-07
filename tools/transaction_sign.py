"""
tools/transaction_sign.py — Transaction Signing Tool
====================================================
KinetiFi Casper MCP Server — Python Port
"""

from __future__ import annotations
import json
from server import mcp
from utils.config import get_config
from utils.signer import WritePolicy, FileSpendLedger, WriteAuditLog, CasperSigner

_signer_instance = None

def get_signer() -> CasperSigner:
    global _signer_instance
    if _signer_instance is None:
        config = get_config()
        if not config.writes_enabled:
            raise Exception("Writes are disabled. Run the server with --enable-writes.")
        
        policy = WritePolicy.load(str(config.policy_path))
        
        # Spend ledger
        ledger_path = str(config.project_root / "config" / "spend-ledger.json")
        ledger = FileSpendLedger(ledger_path)
        
        # Audit log
        audit_path = str(config.project_root / "config" / "audit.log")
        audit_log = WriteAuditLog(audit_path)
        
        # RPC URL based on network
        rpc_url = "https://rpc.mainnet.casperlabs.io/rpc" if config.network == "mainnet" else "https://rpc.testnet.casperlabs.io/rpc"
        
        _signer_instance = CasperSigner(
            policy=policy,
            ledger=ledger,
            audit_log=audit_log,
            key_path=str(config.key_path),
            key_algo=config.key_algo,
            rpc_url=rpc_url
        )
    return _signer_instance

@mcp.tool()
async def SignAndSubmitTransaction(unsigned_transaction_json_str: str) -> str:
    """
    Submits a previously built Casper 2.0 Version1 Transaction envelope for policy enforcement, signing, and broadcasting.
    The private key never leaves the server process. Returns the transaction hash and status.
    
    Args:
        unsigned_transaction_json_str: The JSON string of the transaction envelope built by a Build*Transaction tool.
    """
    try:
        tx_json = json.loads(unsigned_transaction_json_str)
    except json.JSONDecodeError:
        return "Error: Invalid JSON string provided."

    signer = get_signer()
    
    try:
        tx_hash = signer.sign_and_submit(tx_json)
        return f"### Transaction Successfully Submitted\n- **Status:** `SIGNED_AND_BROADCASTED`\n- **Transaction Hash:** `{tx_hash}`\n\nYou can track the status using standard block explorers."
    except Exception as e:
        return f"### Transaction Failed\n- **Error:** `{str(e)}`\n\nThe transaction was rejected by the policy engine or the node."
