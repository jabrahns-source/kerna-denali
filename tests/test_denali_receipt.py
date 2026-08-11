#!/usr/bin/env python3
"""Unit tests for Denali deterministic receipt processor."""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from denali_receipt import process_receipt, chain_receipts, merkle_root, ExecutionReceipt


def test_basic_receipt():
    payload = {
        "receipt_id": "t1",
        "timestamp_unix": 1723400000,
        "input_data": {"a": 1},
        "output_data": {"b": 2},
        "carbon_scope2_g": 100,
    }
    r = process_receipt(payload)
    assert r.gate_passed is True
    assert r.carbon_scope2_kg == 100
    h = r.compute_hash()
    assert len(h) == 64
    assert isinstance(h, str)


def test_gate_reject_negative_carbon():
    payload = {
        "receipt_id": "t2",
        "timestamp_unix": 1723400000,
        "input_data": {},
        "output_data": {},
        "carbon_scope2_g": -1,
    }
    r = process_receipt(payload)
    assert r.gate_passed is False


def test_chain_determinism():
    payloads = [
        {
            "receipt_id": f"c{i}",
            "timestamp_unix": 1723400000 + i,
            "input_data": {"i": i},
            "output_data": {"o": i},
            "carbon_scope2_g": i * 10,
        }
        for i in range(3)
    ]
    chain1 = chain_receipts(payloads)
    chain2 = chain_receipts(payloads)
    assert [r.compute_hash() for r in chain1] == [r.compute_hash() for r in chain2]
    assert chain1[1].prev_receipt_hash == chain1[0].compute_hash()


def test_merkle():
    hs = ["a" * 64, "b" * 64, "c" * 64]
    root = merkle_root(hs)
    assert len(root) == 64
    assert merkle_root(hs) == root  # deterministic


if __name__ == "__main__":
    test_basic_receipt()
    test_gate_reject_negative_carbon()
    test_chain_determinism()
    test_merkle()
    print("All Denali receipt tests passed.")
