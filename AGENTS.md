# AGENTS.md — Agentic Cache Hierarchy Design

## What this project is
An Approach C loop that designs a two-level (L1 + L2) cache hierarchy. The agent **proposes** a design, the
**ground** (`cachedesign`: my own pure-Python simulator + four trace generators + latency model) **computes**
hit counts, the kind of every L1 miss, and AMAT; the agent **reads** the per-workload results and **adjusts**.
A human sets the goal, approves at the halfway checkpoint, and verifies the final design.
`docs/spec.md` is the source of truth; if this file and the spec disagree, the spec wins.

## The boundary (most important rule)
- **The ground computes. You never do.** Every hit count, miss count, miss kind, hit time and AMAT you report must
  come from a call to the `evaluate_design` tool in this session. Never estimate, interpolate or work out a number
  yourself. If you have no run for a design, say so.
- **Cite the `run_id`** of the call behind every number you quote.
- **You reason about:** which design to try next and why, the dominant miss kind per workload (read
  `l1_miss_kinds` in the answer; do not guess it), and trade-offs between workloads.

## The tool
- MCP server `cachedesign` (`cache_server.py`, started by `.mcp.json`), one tool: `evaluate_design`.
- One call = one evaluation = one unit of the evaluation budget (**30** per search, docs/spec.md).
- A refused design comes back as `{"error": ..., "limits": ...}`: read the limits, fix the design, try again.
  A refused call still counts against the budget.

## Valid designs (check before you call)
| Input | Allowed |
| --- | --- |
| `l1_size_kb` | 4, 8, 16, 32, 64 |
| `l1_ways` | 1, 2, 4, 8 |
| `l2_size_kb` | 64, 128, 256, 512, larger than L1 |
| `l2_ways` | 4, 8, 16 |
| `block_bytes` | 32, 64, 128 (shared by L1 and L2) |
| `policy` | `LRU`, `FIFO` |
| `inclusive` | true, false |
| L1 + L2 | at most **520 KB** (a 512 KB L2 fits only with a 4 or 8 KB L1) |

## Commands (for the human; the agent uses the tool)
- Install / sync: `uv sync`
- All tests: `uv run pytest -q` (unit, functional, boundary)
- Lint as CI does: `uv run flake8 . --count --select=E9,F63,F7,F82 --show-source --statistics`
- One design by hand: `uv run python -m cachedesign.evaluate '<design as JSON>'`
- Check the server like Copilot does: `uv run python tools/check_server.py`
- The record of the agent's calls: `uv run python tools/show_calls.py`
- Never activate a venv; always prefix with `uv run`.

## Layout
- `src/cachedesign/sim.py` — the simulator (adapted from my MMS hw1): L1 + L2, LRU/FIFO, write-no-allocate,
  optional inclusive L2, and the kind of every L1 miss (SC1, SC2).
- `src/cachedesign/traces.py` — the four deterministic workloads.
- `src/cachedesign/latency.py` — the latency model and AMAT (SC4, SC5).
- `src/cachedesign/evaluate.py` — design space, budget check, one evaluation, command line (SC3, SC6, SC7).
- `cache_server.py`, `.mcp.json` — the MCP server (SC8). `runs/calls.jsonl` — the record (not in git).
- `tests/unit`, `tests/functional`, `tests/boundary` — tests named after the SC they check; CI runs all three.
- `scripts/probe_ground.py` — the W06 qualification probe. `scripts/crosscheck_pycachesim.py` — independent check.
- `.github/hooks/` — the agent may read tests and add new ones, but may not change committed ones.

## Rules for working in this repo
- Do not edit committed tests, `src/cachedesign/sim.py`, `traces.py` or `latency.py` to make a result look better.
  If you think a test or the spec is wrong, stop and tell the human.
- Do not install packages without asking; check that a package exists and is the intended one first.
- Stay inside the evaluation budget. Stop and report when it is spent.
- Commits you author must include `Assisted-by: <harness and model>`; the human pushes.
- Use the terms in `GLOSSARY.md`; avoid the words it lists under *Avoid*.

## Human checkpoints
1. Before the first evaluation: confirm goal, capacity budget and evaluation budget.
2. After 15 evaluations: summarise the best design so far (with its run_id) and your current hypothesis; wait.
3. At the end: report the best design with its run_id; the human re-runs it and checks the record.
