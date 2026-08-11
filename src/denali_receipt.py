#!/usr/bin/env python3
"""
Kerna-Denali Substrate — Deterministic Execution Receipt Processor
Even The Odds Foundry / Kerna-Ledger

Zero stochastic drift. Integer arithmetic only. VERA-compatible receipts.
Synthesizes symbolic gate checks with carbon-aware metadata placeholders
that remain deterministic (static sample data for offline verification).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, asdict
from typing import Any, Dict, List, Optional


@dataclass(frozen=True)
class ExecutionReceipt:
    """Immutable, hash-chained execution receipt."""
    receipt_id: str
    timestamp_unix: int
    gate_passed: bool
    statute_refs: tuple  # e.g. ("SB253", "CCPA")
    input_hash: str
    output_hash: str
    prev_receipt_hash: str
    carbon_scope2_kg: int  # integer grams scaled *1000 for determinism
    signature_placeholder: str  # Ed25519 hex in production; deterministic stub here

    def canonical_bytes(self) -> bytes:
        # JCS-like deterministic serialization (sorted keys, no whitespace variance)
        d = asdict(self)
        d["statute_refs"] = list(self.statute_refs)
        return json.dumps(d, sort_keys=True, separators=(",", ":")).encode("utf-8")

    def compute_hash(self) -> str:
        return hashlib.sha256(self.canonical_bytes()).hexdigest()


def merkle_root(hashes: List[str]) -> str:
    """Simple deterministic Merkle root (pairwise SHA-256)."""
    if not hashes:
        return hashlib.sha256(b"").hexdigest()
    level = list(hashes)
    while len(level) > 1:
        next_level = []
        for i in range(0, len(level), 2):
            left = level[i]
            right = level[i + 1] if i + 1 < len(level) else left
            combined = (left + right).encode("utf-8")
            next_level.append(hashlib.sha256(combined).hexdigest())
        level = next_level
    return level[0]


def process_receipt(
    payload: Dict[str, Any],
    prev_hash: str = "0" * 64,
    statute_refs: Optional[List[str]] = None,
) -> ExecutionReceipt:
    """
    Deterministic gate: reject if required fields missing or carbon value non-integer.
    All arithmetic integer. No floats, no randomness.
    """
    if statute_refs is None:
        statute_refs = ["SB253"]

    required = ["receipt_id", "timestamp_unix", "input_data", "output_data", "carbon_scope2_g"]
    for k in required:
        if k not in payload:
            raise ValueError(f"Missing required field: {k}")

    carbon_g = payload["carbon_scope2_g"]
    if not isinstance(carbon_g, int):
        raise ValueError("carbon_scope2_g must be integer (grams)")

    input_hash = hashlib.sha256(
        json.dumps(payload["input_data"], sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    output_hash = hashlib.sha256(
        json.dumps(payload["output_data"], sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()

    # Simple gate: carbon must be non-negative and timestamp positive
    gate_passed = carbon_g >= 0 and payload["timestamp_unix"] > 0

    receipt = ExecutionReceipt(
        receipt_id=str(payload["receipt_id"]),
        timestamp_unix=int(payload["timestamp_unix"]),
        gate_passed=gate_passed,
        statute_refs=tuple(statute_refs),
        input_hash=input_hash,
        output_hash=output_hash,
        prev_receipt_hash=prev_hash,
        carbon_scope2_kg=carbon_g,  # stored as grams; field name historical
        signature_placeholder="deterministic-stub-" + input_hash[:16],
    )
    return receipt


def chain_receipts(payloads: List[Dict[str, Any]]) -> List[ExecutionReceipt]:
    """Produce a hash-chained list of receipts."""
    chain: List[ExecutionReceipt] = []
    prev = "0" * 64
    for p in payloads:
        r = process_receipt(p, prev_hash=prev)
        chain.append(r)
        prev = r.compute_hash()
    return chain


if __name__ == "__main__":
    sample = {
        "receipt_id": "denali-001",
        "timestamp_unix": 1723400000,
        "input_data": {"query": "scope2-emission-check"},
        "output_data": {"status": "compliant", "delta_g": 0},
        "carbon_scope2_g": 1250,
    }
    r = process_receipt(sample)
    print("Receipt hash:", r.compute_hash())
    print("Gate passed:", r.gate_passed)
    print("Canonical:", r.canonical_bytes().decode()[:120], "...")
