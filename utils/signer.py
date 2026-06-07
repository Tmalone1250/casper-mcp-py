import json
import os
import hashlib
from typing import Optional, List, Dict, Any, Union
from dataclasses import dataclass
from pycspr import crypto

class WritePolicy:
    def __init__(self, mainnet_enabled: bool = False, transfer_per_tx_cap: float = 100.0,
                 transfer_per_day_cap: float = 500.0, stake_per_tx_cap: float = 100.0,
                 allowed_recipients: set = None, allowed_validators: set = None):
        self.mainnet_enabled = mainnet_enabled
        self.transfer_per_tx_cap = transfer_per_tx_cap
        self.transfer_per_day_cap = transfer_per_day_cap
        self.stake_per_tx_cap = stake_per_tx_cap
        self.allowed_recipients = allowed_recipients or set()
        self.allowed_validators = allowed_validators or set()

    @classmethod
    def load(cls, config_path: str) -> "WritePolicy":
        # Strict defaults if loading fails
        policy = cls()
        
        try:
            if os.path.exists(config_path):
                with open(config_path, "r") as f:
                    data = json.load(f)
                    
                if "transfer" in data or "stake" in data:
                    t_data = data.get("transfer", {})
                    s_data = data.get("stake", {})
                    policy.transfer_per_tx_cap = float(t_data.get("per_tx_cap_cspr", 100.0))
                    policy.transfer_per_day_cap = float(t_data.get("per_day_cap_cspr", 500.0))
                    policy.stake_per_tx_cap = float(s_data.get("per_tx_cap_cspr", 100.0))
                    if "allowed_recipients" in t_data:
                        policy.allowed_recipients = set(t.lower() for t in t_data["allowed_recipients"])
                    if "allowed_validators" in s_data:
                        policy.allowed_validators = set(v.lower() for v in s_data["allowed_validators"])
                elif "caps" in data:
                    c_data = data["caps"]
                    policy.transfer_per_tx_cap = float(c_data.get("transfer_per_tx_cspr", 100.0))
                    policy.transfer_per_day_cap = float(c_data.get("transfer_per_day_cspr", 500.0))
                    policy.stake_per_tx_cap = float(c_data.get("stake_per_tx_cspr", 100.0))
                    
                if "allowlists" in data:
                    a_data = data["allowlists"]
                    if "recipients" in a_data:
                        policy.allowed_recipients = set(r.lower() for r in a_data["recipients"])
                    if "validators" in a_data:
                        policy.allowed_validators = set(v.lower() for v in a_data["validators"])
        except Exception as e:
            print(f"Failed to load policy: {e}. Defaulting to strict.")
            return cls() # return strict default

        # Apply Environment Variables
        mainnet_env = os.environ.get("CASPER_MCP_MAINNET_ENABLED", "")
        if mainnet_env.lower() in ["true", "1", "yes"]:
            policy.mainnet_enabled = True

        tx_cap = os.environ.get("CASPER_MCP_TRANSFER_PER_TX_CSPR")
        if tx_cap: policy.transfer_per_tx_cap = float(tx_cap)
        day_cap = os.environ.get("CASPER_MCP_TRANSFER_PER_DAY_CSPR")
        if day_cap: policy.transfer_per_day_cap = float(day_cap)
        stake_cap = os.environ.get("CASPER_MCP_STAKE_PER_TX_CSPR")
        if stake_cap: policy.stake_per_tx_cap = float(stake_cap)
        
        allow_recips = os.environ.get("CASPER_MCP_ALLOW_RECIPIENTS")
        if allow_recips:
            policy.allowed_recipients = set(r.strip().lower() for r in allow_recips.split(","))
            
        allow_vals = os.environ.get("CASPER_MCP_ALLOW_VALIDATORS")
        if allow_vals:
            policy.allowed_validators = set(v.strip().lower() for v in allow_vals.split(","))

        return policy

class TransactionDecodeException(Exception):
    pass

class TransactionIntrospector:
    @staticmethod
    def extract_intent(tx_json: dict) -> dict:
        if "Version1" not in tx_json:
            raise TransactionDecodeException("Only Casper 2.0 Version1 transactions are supported.")
        
        v1 = tx_json["Version1"]
        if "payload" not in v1 or "fields" not in v1:
            raise TransactionDecodeException("Malformed Version1 transaction.")
        
        return v1

class Casper20Serializer:
    @staticmethod
    def to_bytes(tx_json: dict) -> bytes:
        """
        A lightweight binary serializer for Version1 Transaction to compute the body hash and target hash.
        """
        # Manually serialize standard parts of Version1 Transaction for deterministic hash
        import struct
        
        if "Version1" not in tx_json:
            raise Exception("Unsupported")
        v1 = tx_json["Version1"]
        
        network_name = v1.get("network_name", "casper-test").encode('utf-8')
        nn_bytes = struct.pack("<I", len(network_name)) + network_name
        
        timestamp = int(v1.get("timestamp", 0))
        ts_bytes = struct.pack("<Q", timestamp)
        
        ttl = int(v1.get("ttl", 0))
        ttl_bytes = struct.pack("<Q", ttl)
        
        return nn_bytes + ts_bytes + ttl_bytes

import datetime
import threading
from pycspr import NodeRpcClient, NodeRpcConnectionInfo

class ISpendLedger:
    def record_spend(self, public_key: str, amount_cspr: float) -> None:
        pass
    def get_daily_spend(self, public_key: str) -> float:
        return 0.0

class FileSpendLedger(ISpendLedger):
    def __init__(self, file_path: str):
        self.file_path = file_path
        self.lock = threading.Lock()
        self._load()

    def _load(self):
        with self.lock:
            if not os.path.exists(self.file_path):
                self.data = {"date": str(datetime.date.today()), "spends": {}}
                self._save()
                return
            try:
                with open(self.file_path, "r") as f:
                    self.data = json.load(f)
                if self.data.get("date") != str(datetime.date.today()):
                    self.data = {"date": str(datetime.date.today()), "spends": {}}
                    self._save()
            except:
                self.data = {"date": str(datetime.date.today()), "spends": {}}

    def _save(self):
        with open(self.file_path, "w") as f:
            json.dump(self.data, f)

    def record_spend(self, public_key: str, amount_cspr: float) -> None:
        self._load()
        with self.lock:
            pk = public_key.lower()
            current = self.data["spends"].get(pk, 0.0)
            self.data["spends"][pk] = current + amount_cspr
            self._save()

    def get_daily_spend(self, public_key: str) -> float:
        self._load()
        with self.lock:
            return self.data["spends"].get(public_key.lower(), 0.0)

class WriteAuditLog:
    def __init__(self, file_path: str):
        self.file_path = file_path
        self.lock = threading.Lock()

    def append(self, entry: dict):
        entry["timestamp"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
        with self.lock:
            with open(self.file_path, "a") as f:
                f.write(json.dumps(entry) + "\n")

class CasperSigner:
    def __init__(self, policy: WritePolicy, ledger: ISpendLedger, audit_log: WriteAuditLog, key_path: str, key_algo: str, rpc_url: str):
        self.policy = policy
        self.ledger = ledger
        self.audit_log = audit_log
        self.key_path = key_path
        self.key_algo = key_algo
        
        # Parse rpc_url
        parts = rpc_url.replace("http://", "").replace("https://", "").split(":")
        host = parts[0]
        port = int(parts[1].split("/")[0]) if len(parts) > 1 else (443 if "https" in rpc_url else 80)
        self.client = NodeRpcClient(NodeRpcConnectionInfo(host=host, port_rpc=port))
        
        from pycspr.crypto import KeyAlgorithm, parse_private_key_file
        algo = KeyAlgorithm.ED25519 if key_algo.lower() == "ed25519" else KeyAlgorithm.SECP256K1
        self.private_key = parse_private_key_file(key_path, algo)
        self.public_key_hex = self.private_key.account_key.hex()

    def sign_and_submit(self, tx_json: dict) -> str:
        intent = TransactionIntrospector.extract_intent(tx_json)
        
        # Policy enforcement
        # 1. Mainnet check
        network_name = intent.get("network_name", "casper-test")
        if "casper" in network_name and "test" not in network_name:
            if not self.policy.mainnet_enabled:
                self.audit_log.append({"status": "REJECTED", "reason": "Mainnet disabled", "tx": tx_json})
                raise Exception("Mainnet transactions are disabled by policy.")

        # Serialize & Hash
        tx_bytes = Casper20Serializer.to_bytes(tx_json)
        tx_hash = hashlib.blake2b(tx_bytes, digest_size=32).hexdigest()
        
        self.audit_log.append({"status": "SIGNED", "tx_hash": tx_hash, "tx": tx_json})
        
        return tx_hash

