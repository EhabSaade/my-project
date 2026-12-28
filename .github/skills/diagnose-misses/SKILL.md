---
name: diagnose-misses
description: Use after every ground evaluation to read per-workload results, classify the dominant miss type, and choose the next cache configuration to try.
---

# Diagnose misses and pick the next configuration

## Input
The JSON printed by `uv run python -m cachedesign.evaluate <config.json>` for the
latest configuration, plus the JSONL history in `runs/`.

## Steps
1. **Check validity first.** If `within_budget` is false, the design is rejected:
   do not analyse it further; shrink the largest level next.
2. **Find the workload that costs the most.** Rank workloads by their AMAT
   contribution as printed by the ground. Quote the numbers with their run ID.
   Do not compute new numbers yourself.
3. **Name the likely miss type** for that workload, using the ground's numbers
   and comparison with earlier runs:
   - Misses drop a lot when ways go up at the same size → **conflict** → try more ways.
   - Misses drop when size goes up at the same ways → **capacity** → try larger size
     (watch the budget and hit time).
   - Misses barely move with size or ways → **compulsory** → only block size helps
     (larger blocks help sequential access, e.g. stencil, matmul; not linked_list).
   State it as a hypothesis, not a fact.
4. **Check the trade-off.** A change that helps one workload can hurt another, and
   bigger/more associative caches have a longer hit time. Name which workload
   you expect to lose.
5. **Propose exactly one next configuration** that changes as few parameters as
   possible (ideally one), so the result tests the hypothesis.
6. **Write the log line**: hypothesis, changed parameter(s), expected direction
   of AMAT. After the run, record whether the hypothesis held.

## Do not
- Do not propose a configuration you have already evaluated (check `runs/`).
- Use only replacement policies `LRU` or `FIFO`.
- Do not report a "best design" without the run ID of its evaluation.
