"""Print the server's call record (runs/calls.jsonl), one line per call. No AI involved.

    uv run python tools/show_calls.py
"""
import json
import os
from pathlib import Path

LOG = Path(os.environ.get("CALL_LOG") or Path(__file__).resolve().parents[1] / "runs" / "calls.jsonl")


def short(d):
    return (f"L1 {d['l1_size_kb']}KB/{d['l1_ways']}w  L2 {d['l2_size_kb']}KB/{d['l2_ways']}w  "
            f"{d['block_bytes']}B {d['policy']} {'incl' if d['inclusive'] else 'non-incl'}")


def main():
    if not LOG.exists():
        print(f"No calls yet ({LOG} does not exist).")
        return
    lines = [json.loads(x) for x in LOG.read_text(encoding="utf-8").splitlines() if x.strip()]
    for rec in lines:
        a = rec["answer"]
        result = f"refused: {a['error']}" if "error" in a else f"mean AMAT {a['amat_mean']:.3f}"
        print(f"{rec['time']}  run {rec.get('run_id', '?'):>3}  {short(rec['inputs'])}  ->  {result}")
    print(f"({len(lines)} call(s) in {LOG})")


if __name__ == "__main__":
    main()
