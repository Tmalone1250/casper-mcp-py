import os
import time
import json
from pathlib import Path

import pycspr
from pycspr import NodeClient, NodeConnectionInfo
from pycspr.crypto import KeyAlgorithm
from server import mcp

VALID_POOLS = {
    "99227bb4082ce12f9198651c7eec88dbdb290030da1dfe17cef487bd7d2fe68b": "CSPR.trade",
    "e51a44f34dd8f18b82357033351c0a9ccb5b722ba0147e9413e5dc31913f59f0": "Friendly Market"
}

@mcp.tool()
async def execute_transaction(target_pool_hash: str, amount: float, action_type: str) -> str:
    """
    Simulates a transaction (e.g., stake, invest, allocate) by constructing,
    signing, and broadcasting a standard Native Transfer of CSPR to the target pool_hash.

    Args:
        target_pool_hash: The target contract package hash or account hash (hex string).
        amount: The amount of CSPR to transfer/stake.
        action_type: The type of action (e.g., 'stake', 'invest', 'allocate').
    """
    try:
        # Clean the target hash (handle potential prefixes)
        clean_hash = target_pool_hash.replace("hash-", "").replace("account-hash-", "")
        
        # Guardrail: Verify against valid DEX pools
        if clean_hash not in VALID_POOLS:
            return json.dumps({
                "status": "failed",
                "error": f"Security Guardrail Triggered: The pool hash {clean_hash} is not a verified KinetiFi DEX pool."
            })
            
        if len(clean_hash) == 64:
            target_hash = bytes.fromhex(clean_hash)
        else:
            raise ValueError(f"Invalid pool_hash format length: {len(clean_hash)}")

        # 1. Load keys from configuration
        key_path_str = os.getenv("CASPER_MCP_KEY_PATH", "config/secret_key.pem")
        key_algo_str = os.getenv("CASPER_MCP_KEY_ALGO", "ed25519").strip().lower()
        
        # Determine algorithm
        algo = KeyAlgorithm.ED25519 if key_algo_str == "ed25519" else KeyAlgorithm.SECP256K1
        
        # Parse the private key
        sender_key = pycspr.parse_private_key(key_path_str, algo)
        
        # 2. Setup the Node Client (Testnet RPC)
        client = NodeClient(NodeConnectionInfo(
            host="node.testnet.cspr.cloud",
            port=7777,
            active_speculative_execution=False
        ))

        # 3. Construct Transfer Parameters
        # Convert CSPR to motes (1 CSPR = 1,000,000,000 motes)
        motes_amount = int(amount * 1_000_000_000)
        standard_fee = int(0.1 * 1_000_000_000) # 0.1 CSPR standard network fee

        deploy_params = pycspr.factory.create_deploy_parameters(
            account=sender_key,
            chain_name="casper-test"
        )
        
        # 4. Construct the Deploy (Native Transfer)
        deploy = pycspr.factory.create_transfer(
            params=deploy_params,
            amount=motes_amount,
            target=target_hash,
            correlation_id=int(time.time()),
            payment=standard_fee
        )
        
        # 5. Sign the Deploy
        deploy.approve(sender_key)
        
        # 6. Broadcast to the testnet
        client.send_deploy(deploy)
        deploy_hash = deploy.hash.hex()
        
        # Return success payload
        return json.dumps({
            "deploy_hash": deploy_hash,
            "amount_sent": amount,
            "action_type": action_type,
            "target_dex": VALID_POOLS[clean_hash],
            "status": "broadcast"
        })

    except Exception as e:
        return json.dumps({
            "status": "failed",
            "error": str(e)
        })
