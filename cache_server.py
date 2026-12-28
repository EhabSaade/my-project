"""The cachedesign MCP server: one tool, evaluate_design, in front of the ground (docs/spec.md, SC8).

Built from the course template (Tutorial_8 templates/my_server.py, course staff), four parts:
  PART 1  the ground: cachedesign.evaluate (simulator + traces + latency model). The server computes nothing itself.
  PART 2  the server and its name: "cachedesign", the same key as in .mcp.json.
  PART 3  the menu entry: name, typed inputs and docstring are all the agent sees.
  PART 4  the work: ONE evaluation per call; the limits go back with the numbers; a refused design comes back as text.

No tool searches or optimises: one call = one run of the ground. The search is the agent's job.
Every call is written to runs/calls.jsonl, so you can check the agent's story against the record:
    uv run python tools/show_calls.py
"""
import json
import os
import time
from pathlib import Path

from mcp.server import MCPServer

from cachedesign import evaluate as ground        # PART 1 · the ground

mcp = MCPServer("cachedesign")                    # PART 2 · the server and its name
LOG = Path(os.environ.get("CALL_LOG") or Path(__file__).parent / "runs" / "calls.jsonl")


def reply(inputs, answer):
    """Write one line to the record (runs/calls.jsonl), then send the answer back as JSON."""
    LOG.parent.mkdir(parents=True, exist_ok=True)
    run_id = sum(1 for _ in LOG.open(encoding="utf-8")) + 1 if LOG.exists() else 1
    answer = {"run_id": run_id, **answer}
    with LOG.open("a", encoding="utf-8") as record:
        record.write(json.dumps({"time": time.strftime("%H:%M:%S"), "run_id": run_id,
                                 "inputs": inputs, "answer": answer}) + "\n")
    return json.dumps(answer)


@mcp.tool()                                       # PART 3 · the menu entry
def evaluate_design(l1_size_kb: int, l1_ways: int, l2_size_kb: int, l2_ways: int,
                    block_bytes: int, policy: str = "LRU", inclusive: bool = True) -> str:
    """Evaluate ONE two-level cache design on all four workloads and return its average memory access time (AMAT).

    Lower AMAT is better. Each call is one simulator run and counts against your evaluation budget.

    Args:
        l1_size_kb: L1 size in KB: 4, 8, 16, 32 or 64.
        l1_ways: L1 associativity: 1, 2, 4 or 8.
        l2_size_kb: L2 size in KB: 64, 128, 256 or 512. Must be larger than L1.
        l2_ways: L2 associativity: 4, 8 or 16.
        block_bytes: block (line) size in bytes, shared by L1 and L2: 32, 64 or 128.
        policy: replacement policy, "LRU" or "FIFO".
        inclusive: true = L2 evictions also remove the block from L1.

    L1 + L2 must be at most 520 KB (so a 512 KB L2 allows only a 4 or 8 KB L1). The answer has run_id, per-workload hit counts, the kind of every L1 miss
    (compulsory, capacity, conflict, write), AMAT per workload in cycles, amat_mean, the latency model's
    times, and the limits.
    """
    # PART 4 · the work
    inputs = {"l1_size_kb": l1_size_kb, "l1_ways": l1_ways, "l2_size_kb": l2_size_kb, "l2_ways": l2_ways,
              "block_bytes": block_bytes, "policy": policy, "inclusive": inclusive}
    try:
        result = ground.evaluate(inputs)
    except ValueError as err:                     # a refused design comes back as text
        return reply(inputs, {"error": str(err), "limits": ground.limits()})
    return reply(inputs, {**result, "limits": ground.limits()})


if __name__ == "__main__":
    mcp.run()          # wait for an agent, and answer it (over stdin and stdout)
