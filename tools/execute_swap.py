import os
import time
import json
from pathlib import Path

import pycspr
from pycspr import NodeClient, NodeConnectionInfo
from pycspr.crypto import KeyAlgorithm
from server import mcp

@mcp.tool()
async def execute_swap(pool_hash: str, amount: float) -> str:
    """
    Simulates a single-sided liquidity deposit (swap) by constructing,
    signing, and broadcasting a standard Native Transfer of CSPR to the target pool_hash.

    Args:
        pool_hash: The target contract package hash or account hash (hex string).
        amount: The amount of CSPR to transfer.
    """
    try:
        # 1. Load keys from configuration
        # Resolve path relative to the casper-mcp-py workspace if it's relative
        key_path_str = os.getenv("CASPER_MCP_KEY_PATH", "config/secret_key.pem")
        key_algo_str = os.getenv("CASPER_MCP_KEY_ALGO", "ed25519").strip().lower()
        
        # Determine algorithm
        algo = KeyAlgorithm.ED25519 if key_algo_str == "ed25519" else KeyAlgorithm.SECP256K1
        
        # Parse the private key
        sender_key = pycspr.parse_private_key(key_path_str, algo)
        
        # 2. Setup the Node Client (Testnet RPC)
        # Using the standard testnet RPC node port 7777
        client = NodeClient(NodeConnectionInfo(
            host="node.testnet.cspr.cloud",
            port=7777,
            active_speculative_execution=False
        ))

        # 3. Construct Transfer Parameters
        # Convert CSPR to motes (1 CSPR = 1,000,000,000 motes)
        motes_amount = int(amount * 1_000_000_000)
        standard_fee = int(0.1 * 1_000_000_000) # 0.1 CSPR standard network fee

        # Clean the target hash (handle potential prefixes)
        clean_hash = pool_hash.replace("hash-", "").replace("account-hash-", "")
        if len(clean_hash) == 64:
            target_hash = bytes.fromhex(clean_hash)
        else:
            raise ValueError(f"Invalid pool_hash format length: {len(clean_hash)}")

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
            "status": "broadcast"
        })

    except Exception as e:
        return json.dumps({
            "status": "failed",
            "error": str(e)
        })
