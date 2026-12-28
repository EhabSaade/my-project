"""Cross-check the ground (cachedesign.sim) against pycachesim, an independent simulator. Not part of CI.

pycachesim is NOT a dependency: its C extension mis-builds on some machines (docs/ground-qualification.md).
This script installs it only for this run, and first checks that THIS build of it can be trusted:

  1. trust:  the same runs in 5 fresh processes must give identical results, with no crash, and a
             hand-counted scan (25,000 reads of 8 B, 64 B lines) must give exactly 3,125 misses.
             Every level object is kept alive (a missing reference can let the C code use freed memory).
  2. agree:  on read-only traces of the four workloads, for random designs, cachedesign.sim with
             inclusive=false must give the same L1 hits, L2 hits and memory accesses as pycachesim.

Run from the repo root (safe build flags for new compilers):
  CFLAGS="-O1 -fno-strict-aliasing -Wno-error=incompatible-pointer-types" \
    uv run --with pycachesim python scripts/crosscheck_pycachesim.py
"""
import json
import random
import subprocess
import sys

DESIGNS = 10
RUNS = 5


def pycachesim_counts(design, trace):
    from cachesim import Cache, CacheSimulator, MainMemory
    kb, blk = 1024, design["block_bytes"]
    mem = MainMemory()
    l2 = Cache("L2", design["l2_size_kb"] * kb // (blk * design["l2_ways"]), design["l2_ways"], blk, design["policy"])
    mem.load_to(l2)
    mem.store_from(l2)
    l1 = Cache("L1", design["l1_size_kb"] * kb // (blk * design["l1_ways"]), design["l1_ways"], blk, design["policy"],
               store_to=l2, load_from=l2)
    cs = CacheSimulator(l1, mem)
    keep = (mem, l1, l2)                      # keep every level alive while the C code uses it
    for _, address in trace:
        cs.load(address, length=1)
    st = {s["name"]: s for s in cs.stats()}
    del keep
    return {"l1_hit": st["L1"]["HIT_count"], "l2_hit": st["L2"]["HIT_count"], "mem": st["L2"]["MISS_count"]}


def designs():
    from cachedesign import evaluate as g
    rng = random.Random(1)
    out = []
    while len(out) < DESIGNS:
        d = {k: rng.choice(v) for k, v in g.DESIGN_SPACE.items()}
        try:
            out.append(g.validate(d))
        except ValueError:
            pass
    return out


def read_traces():
    from cachedesign.traces import workloads
    return {name: tuple(x for x in t if x[0] == "R") for name, t in workloads().items()}


def child():
    """One fresh process: the hand-counted scan plus every design on every read-only trace."""
    scan = [("R", a) for a in range(0, 200_000, 8)]
    base = {"l1_size_kb": 32, "l1_ways": 8, "l2_size_kb": 256, "l2_ways": 8, "block_bytes": 64, "policy": "LRU"}
    out = {"scan": pycachesim_counts(base, scan), "runs": []}
    traces = read_traces()
    for d in designs():
        out["runs"].append({name: pycachesim_counts(d, t) for name, t in traces.items()})
    print(json.dumps(out, sort_keys=True))


def main():
    print(f"1. trust: {RUNS} fresh processes ...", flush=True)
    outputs, crashes = [], []
    for _ in range(RUNS):
        p = subprocess.run([sys.executable, __file__, "--child"], capture_output=True, text=True)
        if p.returncode != 0:
            crashes.append((p.stderr.strip().splitlines() or ["(no message)"])[-1][:150])
        else:
            outputs.append(p.stdout.strip().splitlines()[-1])
    distinct = len(set(outputs))
    scan_ok = bool(outputs) and json.loads(outputs[0])["scan"]["mem"] == 3125
    trusted = not crashes and distinct == 1 and scan_ok
    print(f"   crashes={len(crashes)} distinct_results={distinct} hand_count_scan_ok={scan_ok}"
          f" -> {'TRUSTED' if trusted else 'NOT TRUSTED'}")
    for c in crashes[:3]:
        print("   crash:", c)
    if not trusted:
        print("VERDICT: this pycachesim build cannot be trusted on this machine; no cross-check possible.")
        return 1

    print("2. agree: cachedesign.sim (inclusive=false) vs pycachesim, read-only traces ...", flush=True)
    from cachedesign.sim import Hierarchy
    ref = json.loads(outputs[0])["runs"]
    agree = total = 0
    traces = read_traces()
    for d, pcs in zip(designs(), ref):
        for name, t in traces.items():
            h = Hierarchy(d["block_bytes"], d["l1_ways"], d["l1_size_kb"] * 1024, d["l2_ways"],
                          d["l2_size_kb"] * 1024, inclusive=False, policy=d["policy"])
            c = h.run(t)
            ours = {"l1_hit": c.l1_hit, "l2_hit": c.l2_hit, "mem": c.mem}
            total += 1
            if ours == pcs[name]:
                agree += 1
            else:
                print(f"   differ: {name} {d} ours={ours} pycachesim={pcs[name]}")
    print(f"   agree on {agree} of {total} (design, workload) pairs")
    print("VERDICT:", "the two simulators agree" if agree == total else "the simulators DISAGREE: investigate")
    return 0 if agree == total else 1


if __name__ == "__main__":
    if sys.argv[1:] == ["--child"]:
        child()
    else:
        raise SystemExit(main())
