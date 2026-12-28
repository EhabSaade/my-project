"""SC7: run the real command line, the way a person does, and check its output and exit code."""
import json
import subprocess
import sys

GOOD = {"l1_size_kb": 32, "l1_ways": 8, "l2_size_kb": 256, "l2_ways": 8,
        "block_bytes": 64, "policy": "LRU", "inclusive": True}


def run(arg):
    return subprocess.run([sys.executable, "-m", "cachedesign.evaluate", arg],
                          capture_output=True, text=True, timeout=60)


def test_sc7_valid_design_prints_json_and_exits_0():
    p = run(json.dumps(GOOD))
    assert p.returncode == 0
    out = json.loads(p.stdout)
    assert out["design"] == GOOD and out["amat_mean"] > 0


def test_sc7_over_budget_is_refused_with_exit_2():
    p = run(json.dumps({**GOOD, "l1_size_kb": 16, "l2_size_kb": 512}))
    assert p.returncode == 2
    assert p.stderr.startswith("error:") and "budget" in p.stderr
    assert p.stdout == ""


def test_sc7_not_json_is_refused_with_exit_2():
    p = run("not json")
    assert p.returncode == 2 and p.stderr.startswith("error:")
