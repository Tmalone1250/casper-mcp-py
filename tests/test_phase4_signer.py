import pytest
import os
import json
import hashlib
from utils.signer import WritePolicy, TransactionIntrospector, TransactionDecodeException, Casper20Serializer

def test_write_policy_defaults():
    # Test strict defaults on missing file
    policy = WritePolicy.load("non_existent.json")
    assert not policy.mainnet_enabled
    assert policy.transfer_per_tx_cap == 100.0
    assert policy.transfer_per_day_cap == 500.0
    assert policy.stake_per_tx_cap == 100.0
    assert len(policy.allowed_recipients) == 0
    assert len(policy.allowed_validators) == 0

def test_write_policy_env_overrides(monkeypatch):
    monkeypatch.setenv("CASPER_MCP_TRANSFER_PER_TX_CSPR", "250.5")
    monkeypatch.setenv("CASPER_MCP_ALLOW_RECIPIENTS", "01ab,02cd")
    
    policy = WritePolicy.load("non_existent.json")
    assert policy.transfer_per_tx_cap == 250.5
    assert "01ab" in policy.allowed_recipients
    assert "02cd" in policy.allowed_recipients

def test_introspector_fail_closed_on_bad_json():
    # Should fail if not Version1
    with pytest.raises(TransactionDecodeException):
        TransactionIntrospector.extract_intent({"Deploy": {"hash": "00"}})

def test_casper20_serializer():
    # Hardcoded known-good Casper 2.0 transaction payload
    tx_json = {
        "Version1": {
            "network_name": "casper-test",
            "timestamp": 1716900000000,
            "ttl": 7200000,
        }
    }
    
    encoded = Casper20Serializer.to_bytes(tx_json)
    
    # expected bytes: 
    # network_name: 11 (0x0b000000) + 'casper-test' (0x6361737065722d74657374)
    # timestamp: 1716900000000 (0x00d418da2c8f0100) -> 00 d4 18 da 2c 8f 01 00
    # ttl: 7200000 (0x80bcfd0000000000) -> 80 bc fd 00 00 00 00 00
    
    expected_hex = "0b0000006361737065722d7465737400f136bf8f01000000dd6d0000000000"
    assert encoded.hex() == expected_hex

    # calculate blake2b
    h = hashlib.blake2b(encoded, digest_size=32).hexdigest()
    assert len(h) == 64
