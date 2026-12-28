"""Evaluate ONE cache design over all four workloads (docs/spec.md, SC3, SC5, SC6, SC7).

This is the ground the agent calls. It computes; it never searches.

    uv run python -m cachedesign.evaluate '{"l1_size_kb": 32, "l1_ways": 8, "l2_size_kb": 256,
                                            "l2_ways": 8, "block_bytes": 64, "policy": "LRU", "inclusive": true}'

Exit code: 0 = evaluated, 2 = refused (the reason on stderr as "error: ...").
"""
from __future__ import annotations

import json
import statistics
import sys

from cachedesign import latency
from cachedesign.sim import Hierarchy
from cachedesign.traces import workloads

KB = 1024
CAPACITY_BUDGET_KB = 520          # L1 + L2, SC3. Binding: a 512 KB L2 fits only with a 4 or 8 KB L1

DESIGN_SPACE = {
    "l1_size_kb": [4, 8, 16, 32, 64],
    "l1_ways": [1, 2, 4, 8],
    "l2_size_kb": [64, 128, 256, 512],
    "l2_ways": [4, 8, 16],
    "block_bytes": [32, 64, 128],
    "policy": ["LRU", "FIFO"],
    "inclusive": [True, False],
}


def limits() -> dict:
    """Everything the agent needs to stay inside the rules; sent back with every answer."""
    return {"design_space": DESIGN_SPACE, "capacity_budget_kb": CAPACITY_BUDGET_KB,
            "rule": "l2_size_kb > l1_size_kb and l1_size_kb + l2_size_kb <= capacity_budget_kb"}


def validate(cfg: dict) -> dict:
    """Return a clean copy of a valid design, or raise ValueError saying what is wrong (SC3)."""
    if not isinstance(cfg, dict):
        raise ValueError("a design must be a JSON object")
    missing = [k for k in DESIGN_SPACE if k not in cfg]
    extra = [k for k in cfg if k not in DESIGN_SPACE]
    if missing or extra:
        raise ValueError(f"missing keys {missing}, unknown keys {extra}")
    clean = {}
    for key, allowed in DESIGN_SPACE.items():
        value = cfg[key]
        if isinstance(value, bool) != isinstance(allowed[0], bool) or value not in allowed:
            raise ValueError(f"{key}={value!r} is not allowed; allowed: {allowed}")
        clean[key] = allowed[allowed.index(value)]      # 32.0 -> 32
    if clean["l2_size_kb"] <= clean["l1_size_kb"]:
        raise ValueError("L2 must be larger than L1")
    total = clean["l1_size_kb"] + clean["l2_size_kb"]
    if total > CAPACITY_BUDGET_KB:
        raise ValueError(f"over the capacity budget: {total} KB > {CAPACITY_BUDGET_KB} KB")
    return clean


def evaluate(cfg: dict, params: dict | None = None) -> dict:
    """Run the simulator once per workload and compute AMAT. Raises ValueError for an invalid design."""
    c = validate(cfg)
    t = latency.times(c, params)
    per = {}
    for name, trace in workloads().items():
        h = Hierarchy(c["block_bytes"], c["l1_ways"], c["l1_size_kb"] * KB,
                      c["l2_ways"], c["l2_size_kb"] * KB, inclusive=c["inclusive"], policy=c["policy"])
        n = h.run(trace)
        per[name] = {**n.as_dict(), "accesses": n.accesses,
                     "amat": round(latency.amat(n.l1_hit, n.l2_hit, n.mem, t), 4)}
    return {
        "design": c,
        "per_workload": per,
        "amat_mean": round(statistics.mean(w["amat"] for w in per.values()), 4),
        "capacity_kb": c["l1_size_kb"] + c["l2_size_kb"],
        "latency_cycles": {k: round(v, 4) for k, v in t.items()},
    }


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: python -m cachedesign.evaluate '<design as JSON>'", file=sys.stderr)
        return 2
    try:
        result = evaluate(json.loads(argv[1]))
    except (ValueError, json.JSONDecodeError) as err:
        print(f"error: {err}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
