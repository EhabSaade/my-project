# Ground qualification

Ground = `cachedesign` (own pure-Python two-level cache simulator, adapted from my MMS hw1)
+ four deterministic trace generators + latency model. Evidence from `scripts/probe_ground.py` (W06),
the test suite, and `scripts/crosscheck_pycachesim.py`.

## Why not pycachesim (criterion 3)
The proposal named `pycachesim` 0.3.1. On my laptop (Python 3.12, current GCC, default build flags):
- It only compiled with `CFLAGS=-Wno-error=incompatible-pointer-types`: the C backend mixes pointer types.
- The same design run twice gave **different** AMAT (stencil2d 6.3866 vs 6.3879), and a hand-counted
  sequential scan gave 3,141 misses instead of 3,125.
- Runs ended with nonsense errors (in the standard library, and `'cachesim.backend.Cache' object is not
  subscriptable` inside pycachesim) and then a **segmentation fault** during garbage collection.
- Likely causes: the mixed pointer types are mis-optimised at `-O3` without `-fno-strict-aliasing`, and level
  objects referenced only from C can be freed while still in use.

So pycachesim, as built by default, fails C3. Problem, workloads, objective and agent loop are unchanged; the
simulator is my own. (The W06 pivot-clinic approval rule covers grounds that fail criteria 4 or 6; this one
failed criterion 3.)

pycachesim is kept as an **independent cross-check**, not a dependency: `scripts/crosscheck_pycachesim.py`
builds it with safe flags (`-O1 -fno-strict-aliasing`), keeps every level alive, checks it can be trusted, and
compares it with my simulator. Result on a GCC 11 / Python 3.10 machine (2026-12-28): trusted (5 fresh
processes, identical results, hand count 3,125), and the two simulators **agree on 40 of 40** design/workload
pairs (read-only traces, inclusive = false).

## Criteria
| # | Criterion | Evidence | Verdict |
|---|---|---|---|
| 1 | Importable, callable API | `cachedesign.evaluate.evaluate(design)`; also an MCP tool and a command line. | Pass |
| 2 | Free / open source | My own code in this repo. | Pass |
| 3 | Deterministic | Pure Python, no randomness (linked list uses a fixed seed). Same design → identical result (`test_sc6_...`, `test_sc1_deterministic`); identical numbers on two machines. | Pass |
| 4 | Runs in seconds | 0.4–1.2 s per evaluation of all four workloads (~514k accesses). Limit in the spec: 5 s. | Pass |
| 5 | Testable with pytest | 43 tests, named after the SC they check; hand-counted expected values; CI on every push. | Pass |
| 6 | Complex, not too hard | 2,304 valid designs. 60 random designs: mean AMAT 12.19–20.51 (1.68×); each workload has a different best design; the 520 KB budget binds (the best design trades L1 down to 4 KB for a 512 KB L2); block size no longer always 128 (32 B in 6 of the top 10). **Risk:** a full grid takes under an hour, so the 30-evaluation budget must be justified (spec, open question 1). | Pass, with budget to justify |

## Simulator semantics (also in docs/spec.md, SC1–SC2)
- One block size shared by L1 and L2. Reads allocate in both levels; writes are write-no-allocate.
- Optional inclusive L2 (L2 eviction removes the block from L1). Replacement: LRU or FIFO only.
- Every L1 miss is classified: compulsory, capacity, conflict (3C model with a fully associative LRU shadow), or write.
