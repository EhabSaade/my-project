# Agentic cache hierarchy design: spec

This file is the source of truth. The code follows the spec, and the tests check the code **against the spec**.
If the code and the spec disagree, the code is wrong (or the spec changes first).

## Goal

Find a two-level cache design (L1 + L2) with the **lowest mean AMAT** (average memory access time, in cycles)
over four fixed workloads, inside a **520 KB** capacity budget, using **at most 30 evaluations** of the ground.
The agent proposes a design, the ground evaluates it, the agent reads the per-workload results (including the
kind of every L1 miss) and adjusts. I set the goal and the limits, approve at the halfway checkpoint, and verify
the final design by re-running it.

## Non-goals

Fine to want, but not this project:

- L3 caches, instruction caches, multiple cores, prefetching, TLBs.
- Energy or chip-area models beyond the capacity budget.
- Real program traces: the four workloads are generated, not recorded.
- Different block sizes for L1 and L2.

## Anti-goals

The system must **never**:

- Report a hit count, miss count or AMAT that did not come from a ground run (every number cites a `run_id`).
- Evaluate, or report as a result, a design over the capacity budget or outside the design space.
- Change the traces, the latency model or the tests during a search to make a design look better.
- Tune for one workload and silently ignore the others: the objective is the mean over all four.
- Search inside the tool: one call is one evaluation; the search is the agent's job.

## Constraints

- The ground is `cachedesign` (pure Python, standard library only): `sim.py`, `traces.py`, `latency.py`,
  `evaluate.py`. pycachesim is not a dependency (see `docs/ground-qualification.md`).
- One evaluation of all four workloads takes at most **5 s** on a student laptop.
- The MCP server uses `mcp>=2.3,<3`.
- Evaluation budget for one search: **30** evaluations (the same for the agent and every baseline).

## Boundary

What the model reasons about, and what the ground computes:

| The model (LLM) | The ground (no LLM) |
| --- | --- |
| Which design to try next, and why | Hits and misses per level, per workload |
| A hypothesis about the dominant miss kind | The kind of every L1 miss (compulsory, capacity, conflict, write) |
| Trade-offs between workloads | Hit times and miss penalties (latency model) |
| When to stop, within the budget | AMAT per workload and the mean; the budget check |

The design space (every input the ground accepts):

| Input | Unit | Allowed |
| --- | --- | --- |
| `l1_size_kb` | KB | 4, 8, 16, 32, 64 |
| `l1_ways` | ways | 1, 2, 4, 8 |
| `l2_size_kb` | KB | 64, 128, 256, 512, and larger than L1 |
| `l2_ways` | ways | 4, 8, 16 |
| `block_bytes` | bytes | 32, 64, 128 (shared by L1 and L2) |
| `policy` | | `LRU`, `FIFO` |
| `inclusive` | | `true`, `false` |
| L1 + L2 | KB | at most **520** (binding: a 512 KB L2 fits only with a 4 or 8 KB L1) |

That is 2,304 valid designs (counted by `tests/unit/test_evaluate.py`).

**About `inclusive`.** Inclusion is kept because it is a defining rule of real cache hierarchies. In this design
space it rarely changes the result: L2 is always much larger than L1, so L2 almost never evicts a block that L1 is
still using. Measured: identical mean AMAT at the best design found (10.9248 both ways), and a difference in only
5 of 20 small-L2 designs, at most 0.03 cycles. The agent is expected to discover this within one or two
evaluations rather than spend its budget on it.

## Success criteria

Each criterion has an ID. A test that checks a criterion puts the ID in its name, for example `test_sc3_...`.

### SC1: the simulator

- One block size for both levels; a block is `address // block_bytes`; its set is `block % sets`.
- Reads allocate in L1 and L2. Writes are **write-no-allocate**: a write miss goes to memory and allocates nothing.
- `LRU` refreshes a block on a hit; `FIFO` does not.
- `inclusive = true`: a block evicted from L2 is removed from L1.
- Invalid geometry (not a power of two, fewer lines than ways, unknown policy) is refused with `ValueError`.
- Check: hand-counted traces in `tests/unit/test_sim.py`. Example: 25,000 reads of 8 bytes over 200,000 bytes with
  64-byte lines → **3,125** memory accesses, **21,875** L1 hits.

### SC2: the kind of every L1 miss

Every L1 miss is exactly one of:

- **write**: a write miss (no allocation).
- **compulsory**: a read of a block never read before.
- **capacity**: a read miss that a fully associative LRU L1 of the same number of lines would also have.
- **conflict**: every other read miss (set mapping, or inclusive back-invalidation).

compulsory + capacity + conflict + write = L1 misses = L2 hits + memory accesses.

### SC3: valid designs and the budget

`evaluate` accepts only designs inside the design space with L2 > L1 and L1 + L2 ≤ 520 KB. Anything else is
refused with `ValueError` saying what is wrong, and **nothing is evaluated**.
Example: L1 16 KB + L2 512 KB = 528 KB → refused.

### SC4: the latency model (cycles)

| Quantity | Formula |
| --- | --- |
| L1 hit time HT1 | 1 + 0.5 · log2(L1 KB / 4) + 0.25 · log2(L1 ways) |
| L2 hit time HT2 | 8 + 1.0 · log2(L2 KB / 64) + 0.25 · log2(L2 ways) |
| L2 → L1 transfer XFER | block / 32 |
| Memory access TMEM | 80 + block / 8 |

Example: L1 32 KB 8-way, L2 256 KB 8-way, 64-byte blocks → HT1 = 3.25, HT2 = 10.75, XFER = 2, TMEM = 88.

### SC5: AMAT

AMAT = (L1 hits · HT1 + L2 hits · (HT1 + HT2 + XFER) + memory accesses · (HT1 + HT2 + TMEM)) / accesses.
The objective is the mean AMAT over the four workloads.

Example with the SC4 design: 6 L1 hits, 3 L2 hits, 1 memory access → AMAT = **16.95** cycles.

### SC6: determinism and speed

The same design gives the same result every time, on every machine. One evaluation takes at most 5 s.

### SC7: the command line

```text
uv run python -m cachedesign.evaluate '<design as JSON>'
```

Prints the result as JSON and exits **0**; a refused design prints `error: ...` on stderr and exits **2**.

### SC8: the tool menu (MCP server)

`cache_server.py` is an MCP server named `cachedesign`; `.mcp.json` tells Copilot how to start it.

- One tool, `evaluate_design`, runs the ground **once** and answers in JSON: `run_id`, `design`, `per_workload`
  (hits, miss kinds, AMAT), `amat_mean`, `latency_cycles`, and `limits` (design space and budget, read from
  `evaluate.py`, never typed twice).
- A refused design comes back as `{"error": "...", "limits": {...}}`: not a crash.
- Every call is written to `runs/calls.jsonl` (time, run_id, inputs, answer).
- **No tool searches.** There is no "best design" tool.

### SC9: the loop earns its place (evaluation, not a CI gate)

Measured by `evals/`, not by CI:

- With 30 evaluations, the agent's best mean AMAT is **no worse than random search** with 30 evaluations
  (median of 5 seeds), and at least as good as the model's one-shot design with no feedback.
- The true best design is known from one full grid run (2,304 designs) and reported next to both.

## Open questions (for the grilling)

1. Why 30 evaluations? A full grid takes under an hour (0.4–1.2 s per design), so the budget must be justified (cost per evaluation
   in a real design flow?) or the design space made larger.
2. Where do the latency constants come from (textbook, CACTI-style scaling)? Does the best design change if they
   change by ±25%? (Sensitivity check planned.)
3. How do I tell whether the agent learned from the ground or recalled a textbook design? (The one-shot baseline.)
4. Should the workloads be weighted, or is the plain mean right?
5. Is 520 KB the right budget? (576 KB never bound: the largest design is exactly 576 KB.)
