"""Cheap probe of the ground (cachedesign.sim + traces + latency model) for W06 qualification.

Checks: criterion 4 (seconds per evaluation), criterion 3 (determinism),
criterion 6 (does AMAT vary across configs, and do workloads disagree on the best one?).

Run:  uv run python scripts/probe_ground.py   (from the repo root)
This is a throwaway probe, not the real src/ code. The latency constants are
PLACEHOLDERS - replace them with your documented model in docs/spec.md.
"""
import json
import math
import random
import statistics
import time

from cachedesign.sim import Hierarchy

WORD = 8                      # bytes per double
MEM_LATENCY = 100             # cycles, placeholder
CAPACITY_BUDGET = 576 * 1024  # bytes, placeholder (L1 + L2)


# ---------- deterministic traces: list of (op, address), op in {"R", "W"} ----------
def matmul_naive(n=48):
    A, B, C = 0x100000, 0x200000, 0x300000
    t = []
    for i in range(n):
        for j in range(n):
            for k in range(n):
                t.append(("R", A + (i * n + k) * WORD))
                t.append(("R", B + (k * n + j) * WORD))
            t.append(("R", C + (i * n + j) * WORD))
            t.append(("W", C + (i * n + j) * WORD))
    return t


def matmul_blocked(n=48, bs=8):
    A, B, C = 0x100000, 0x200000, 0x300000
    t = []
    for ii in range(0, n, bs):
        for jj in range(0, n, bs):
            for kk in range(0, n, bs):
                for i in range(ii, ii + bs):
                    for j in range(jj, jj + bs):
                        for k in range(kk, kk + bs):
                            t.append(("R", A + (i * n + k) * WORD))
                            t.append(("R", B + (k * n + j) * WORD))
                        t.append(("R", C + (i * n + j) * WORD))
                        t.append(("W", C + (i * n + j) * WORD))
    return t


def stencil2d(n=128, sweeps=2):
    SRC, DST = 0x400000, 0x500000
    t = []
    for _ in range(sweeps):
        for i in range(1, n - 1):
            for j in range(1, n - 1):
                for di, dj in ((0, 0), (-1, 0), (1, 0), (0, -1), (0, 1)):
                    t.append(("R", SRC + ((i + di) * n + (j + dj)) * WORD))
                t.append(("W", DST + (i * n + j) * WORD))
    return t


def linked_list(nodes=8192, node_bytes=64, passes=3, seed=0):
    BASE = 0x600000
    order = list(range(nodes))
    random.Random(seed).shuffle(order)          # fixed seed -> deterministic
    t = []
    for _ in range(passes):
        for idx in order:
            t.append(("R", BASE + idx * node_bytes))       # next pointer
            t.append(("R", BASE + idx * node_bytes + 8))   # payload
    return t


WORKLOADS = {
    "matmul_naive": matmul_naive(),
    "matmul_blocked": matmul_blocked(),
    "stencil2d": stencil2d(),
    "linked_list": linked_list(),
}


# ---------- latency model (PLACEHOLDER constants) ----------
def hit_time(size_bytes, ways, base, per_doubling_size, per_doubling_ways, ref_size):
    return (base
            + per_doubling_size * max(0.0, math.log2(size_bytes / ref_size))
            + per_doubling_ways * math.log2(ways))


def l1_hit_time(cfg):
    return hit_time(cfg["l1_size"], cfg["l1_ways"], 1.0, 0.5, 0.25, 4 * 1024)


def l2_hit_time(cfg):
    return hit_time(cfg["l2_size"], cfg["l2_ways"], 8.0, 1.0, 0.25, 64 * 1024)


# ---------- the ground ----------
def evaluate(cfg, verbose=False):
    """AMAT per workload = (l1_hit*HT1 + l2_hit*(HT1+HT2) + mem*(HT1+HT2+MEM)) / accesses."""
    per = {}
    ht1, ht2 = l1_hit_time(cfg), l2_hit_time(cfg)
    for name, trace in WORKLOADS.items():
        h = Hierarchy(cfg["block"], cfg["l1_ways"], cfg["l1_size"], cfg["l2_ways"], cfg["l2_size"],
                      inclusive=cfg["inclusive"], policy=cfg["policy"])
        c = h.run(trace)
        amat = (c.l1_hit * ht1 + c.l2_hit * (ht1 + ht2) + c.mem * (ht1 + ht2 + MEM_LATENCY)) / c.accesses
        per[name] = {"counts": c.as_dict(), "amat": round(amat, 4)}
        if verbose:
            print(f"  {name:15s} {c.as_dict()}  AMAT {amat:.4f}", flush=True)
    total = cfg["l1_size"] + cfg["l2_size"]
    return {"config": cfg, "per_workload": per,
            "amat_mean": round(statistics.mean(p["amat"] for p in per.values()), 4),
            "within_budget": total <= CAPACITY_BUDGET}


# ---------- config space ----------
KB = 1024


def random_config(rng):
    while True:
        cfg = {
            "l1_size": rng.choice([4, 8, 16, 32, 64]) * KB,
            "l1_ways": rng.choice([1, 2, 4, 8]),
            "block": rng.choice([32, 64, 128]),
            "l2_size": rng.choice([64, 128, 256, 512]) * KB,
            "l2_ways": rng.choice([4, 8, 16]),
            "policy": rng.choice(["LRU", "FIFO"]),
            "inclusive": rng.choice([True, False]),
        }
        if (cfg["l2_size"] > cfg["l1_size"]
                and cfg["l1_size"] + cfg["l2_size"] <= CAPACITY_BUDGET
                and cfg["l1_size"] // (cfg["block"] * cfg["l1_ways"]) >= 1):
            return cfg


def main():
    print("Trace lengths:", {k: len(v) for k, v in WORKLOADS.items()})
    mid = {"l1_size": 32 * KB, "l1_ways": 8, "block": 64,
           "l2_size": 256 * KB, "l2_ways": 8, "policy": "LRU", "inclusive": True}

    # Criterion 4: speed
    t0 = time.perf_counter()
    r1 = evaluate(mid, verbose=True)
    secs = time.perf_counter() - t0
    print(f"\n[C4 speed] one evaluation (4 workloads): {secs:.2f} s  ->",
          "PASS" if secs < 5 else "SLOW - shrink traces")

    # Criterion 3: determinism
    r2 = evaluate(mid)
    same = json.dumps(r1, sort_keys=True) == json.dumps(r2, sort_keys=True)
    print("[C3 determinism] same config twice gives identical output ->",
          "PASS" if same else "FAIL")
    print("  mid config per-workload AMAT:",
          {k: v["amat"] for k, v in r1["per_workload"].items()})

    # Criterion 6: spread + disagreement between workloads
    rng = random.Random(42)
    seen, results = set(), []
    while len(results) < 30:
        cfg = random_config(rng)
        key = json.dumps(cfg, sort_keys=True)
        if key in seen:
            continue
        seen.add(key)
        results.append(evaluate(cfg))
    means = [r["amat_mean"] for r in results]
    print(f"\n[C6 spread] 30 random configs: AMAT mean min={min(means):.3f} "
          f"max={max(means):.3f} stdev={statistics.stdev(means):.3f} "
          f"(max/min = {max(means) / min(means):.2f}x)")
    best_overall = min(results, key=lambda r: r["amat_mean"])
    print("  best overall:", best_overall["config"], "AMAT", best_overall["amat_mean"])
    winners = {}
    for w in WORKLOADS:
        b = min(results, key=lambda r: r["per_workload"][w]["amat"])
        winners[w] = json.dumps(b["config"], sort_keys=True)
        print(f"  best for {w:15s}: {b['config']}  AMAT {b['per_workload'][w]['amat']}")
    distinct = len(set(winners.values()))
    print(f"  distinct per-workload winners: {distinct} of {len(WORKLOADS)} ->",
          "workloads disagree (good for C6)" if distinct > 1
          else "one config wins everything (C6 risk)")

    with open("probe_results.json", "w") as f:
        json.dump({"speed_s": secs, "deterministic": same, "random30": results}, f, indent=1)
    print("\nFull results written to probe_results.json")


if __name__ == "__main__":
    main()
