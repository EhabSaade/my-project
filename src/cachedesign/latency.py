"""Latency model (docs/spec.md, SC4). All numbers are in CPU cycles.

    L1 hit time  HT1 = 1 + 0.5 * log2(L1 size / 4 KB)  + 0.25 * log2(L1 ways)
    L2 hit time  HT2 = 8 + 1.0 * log2(L2 size / 64 KB) + 0.25 * log2(L2 ways)
    L2 -> L1 transfer of one block      XFER = block / 32
    Memory access (latency + transfer)  TMEM = 80 + block / 8

A bigger or more associative cache is slower to hit; a bigger block costs more to move.
The constants are ASSUMPTIONS for this project (see docs/spec.md, Latency model): they are kept
in one dict so the sensitivity check can vary them, and they are sent back with every result.
"""
from __future__ import annotations

import math

KB = 1024

DEFAULT = {
    "l1_base": 1.0, "l1_per_size_doubling": 0.5, "l1_per_way_doubling": 0.25, "l1_ref_kb": 4,
    "l2_base": 8.0, "l2_per_size_doubling": 1.0, "l2_per_way_doubling": 0.25, "l2_ref_kb": 64,
    "l2_to_l1_bytes_per_cycle": 32, "mem_latency": 80.0, "mem_bytes_per_cycle": 8,
}


def times(cfg: dict, params: dict | None = None) -> dict:
    """Hit times and miss penalties for one configuration (keys as in evaluate.DESIGN_SPACE)."""
    p = DEFAULT if params is None else {**DEFAULT, **params}
    ht1 = (p["l1_base"]
           + p["l1_per_size_doubling"] * math.log2(cfg["l1_size_kb"] / p["l1_ref_kb"])
           + p["l1_per_way_doubling"] * math.log2(cfg["l1_ways"]))
    ht2 = (p["l2_base"]
           + p["l2_per_size_doubling"] * math.log2(cfg["l2_size_kb"] / p["l2_ref_kb"])
           + p["l2_per_way_doubling"] * math.log2(cfg["l2_ways"]))
    xfer = cfg["block_bytes"] / p["l2_to_l1_bytes_per_cycle"]
    tmem = p["mem_latency"] + cfg["block_bytes"] / p["mem_bytes_per_cycle"]
    return {"ht1": ht1, "ht2": ht2, "xfer": xfer, "tmem": tmem}


def amat(l1_hit: int, l2_hit: int, mem: int, t: dict) -> float:
    """Average memory access time over all accesses (SC5).

    An L1 hit costs HT1; an L2 hit costs HT1 + HT2 + XFER; a memory access costs HT1 + HT2 + TMEM.
    """
    n = l1_hit + l2_hit + mem
    if n == 0:
        raise ValueError("empty trace")
    total = (l1_hit * t["ht1"]
             + l2_hit * (t["ht1"] + t["ht2"] + t["xfer"])
             + mem * (t["ht1"] + t["ht2"] + t["tmem"]))
    return total / n
