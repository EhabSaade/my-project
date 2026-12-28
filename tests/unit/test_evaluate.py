"""SC3 (valid designs and the budget) and SC6 (determinism and speed) for cachedesign.evaluate."""
import itertools
import time

import pytest

from cachedesign import evaluate as ground

GOOD = {"l1_size_kb": 32, "l1_ways": 8, "l2_size_kb": 256, "l2_ways": 8,
        "block_bytes": 64, "policy": "LRU", "inclusive": True}


def test_sc3_the_design_space_has_2304_valid_designs():
    valid = 0
    for values in itertools.product(*ground.DESIGN_SPACE.values()):
        try:
            ground.validate(dict(zip(ground.DESIGN_SPACE, values)))
            valid += 1
        except ValueError:
            pass
    assert valid == 2304


@pytest.mark.parametrize("change", [
    {"l2_size_kb": 512, "l1_size_kb": 16},   # 528 KB > 520 KB: over the budget
    {"l2_size_kb": 64, "l1_size_kb": 64},    # L2 not larger than L1
    {"l1_ways": 3},                          # not in the design space
    {"policy": "RR"},                        # random replacement is not allowed
    {"inclusive": 1},                        # must be true or false, not a number
    {"l1_ways": True},                       # must be a number, not true/false
])
def test_sc3_invalid_design_refused(change):
    with pytest.raises(ValueError):
        ground.evaluate({**GOOD, **change})


def test_sc3_missing_or_unknown_keys_refused():
    with pytest.raises(ValueError):
        ground.validate({k: v for k, v in GOOD.items() if k != "policy"})
    with pytest.raises(ValueError):
        ground.validate({**GOOD, "l3_size_kb": 1024})


def test_sc3_largest_l2_fits_only_with_a_small_l1():
    ground.validate({**GOOD, "l2_size_kb": 512, "l1_size_kb": 8})      # 520 KB: allowed
    with pytest.raises(ValueError, match="budget"):
        ground.validate({**GOOD, "l2_size_kb": 512, "l1_size_kb": 16})


def test_sc3_whole_number_floats_are_accepted_as_ints():
    assert ground.validate({**GOOD, "l1_size_kb": 32.0})["l1_size_kb"] == 32


def test_sc5_result_has_amat_for_every_workload():
    r = ground.evaluate(GOOD)
    assert set(r["per_workload"]) == {"matmul_naive", "matmul_blocked", "stencil2d", "linked_list"}
    assert r["amat_mean"] > 0 and r["capacity_kb"] == 288


def test_sc6_same_design_same_result_and_fast():
    start = time.perf_counter()
    first = ground.evaluate(GOOD)
    seconds = time.perf_counter() - start
    assert ground.evaluate(GOOD) == first
    assert seconds < 5.0
