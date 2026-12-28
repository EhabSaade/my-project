"""SC1: hand-countable tests for the simulator. Every expected value is worked out in the comment."""
import pytest

from cachedesign.sim import Cache, Hierarchy

R, W = "R", "W"


def results(h, trace):
    return [h.access(op, a) for op, a in trace]


def big_l2(**kw):
    # 16-byte lines; L2 = 64 lines, 4-way -> 16 sets: never evicts in these tiny tests.
    args = dict(line_size=16, l2_ways=4, l2_size=1024)
    args.update(kw)
    return Hierarchy(**args)


def test_sc1_first_read_misses_then_hits():
    h = big_l2(l1_ways=1, l1_size=32)
    assert results(h, [(R, 0x00), (R, 0x00)]) == ["MEMACC", "L1HIT"]


def test_sc1_same_line_is_one_block():
    # 0x00 and 0x0F are in the same 16-byte line.
    h = big_l2(l1_ways=1, l1_size=32)
    assert results(h, [(R, 0x00), (R, 0x0F), (R, 0x10)]) == ["MEMACC", "L1HIT", "MEMACC"]


def test_sc1_conflict_miss_direct_mapped():
    # L1: 2 lines, direct mapped -> 2 sets. Blocks 0 (0x00) and 2 (0x20) both map to set 0.
    # R 0x00 miss; R 0x20 miss, evicts block 0 from L1 (still in L2); R 0x00 -> L2 hit.
    h = big_l2(l1_ways=1, l1_size=32)
    assert results(h, [(R, 0x00), (R, 0x20), (R, 0x00)]) == ["MEMACC", "MEMACC", "L2HIT"]


def test_sc1_more_ways_removes_conflict():
    # Same trace, L1 2-way (1 set of 2): both blocks fit -> third access hits L1.
    h = big_l2(l1_ways=2, l1_size=32)
    assert results(h, [(R, 0x00), (R, 0x20), (R, 0x00)]) == ["MEMACC", "MEMACC", "L1HIT"]


@pytest.mark.parametrize("policy, expected_last", [("LRU", "L1HIT"), ("FIFO", "L2HIT")])
def test_sc1_lru_vs_fifo(policy, expected_last):
    # L1: one set, 2 ways. Blocks A=0x00, B=0x10, C=0x20.
    # A miss, B miss, A hit (LRU: A becomes most recent; FIFO: order unchanged A,B)
    # C miss: LRU evicts B, FIFO evicts A.  Then A: LRU -> L1 hit, FIFO -> L2 hit.
    h = big_l2(l1_ways=2, l1_size=32, policy=policy)
    trace = [(R, 0x00), (R, 0x10), (R, 0x00), (R, 0x20), (R, 0x00)]
    assert results(h, trace) == ["MEMACC", "MEMACC", "L1HIT", "MEMACC", expected_last]


def test_sc1_write_no_allocate():
    # Write miss goes to memory and does NOT allocate; the following read misses too.
    h = big_l2(l1_ways=1, l1_size=32)
    assert results(h, [(W, 0x40), (R, 0x40), (W, 0x40)]) == ["MEMACC", "MEMACC", "L1HIT"]


@pytest.mark.parametrize("inclusive, expected_last", [(True, "MEMACC"), (False, "L1HIT")])
def test_sc1_inclusive_back_invalidation(inclusive, expected_last):
    # L1: 1 set x 2 ways. L2: 2 lines direct mapped -> 2 sets; blocks 0 and 2 collide in L2 set 0.
    # R block0: miss (L1={0}, L2 set0={0}); R block2: miss, L2 evicts block0.
    # Inclusive -> block0 removed from L1 -> next read of block0 goes to memory.
    h = Hierarchy(line_size=16, l1_ways=2, l1_size=32, l2_ways=1, l2_size=32,
                  inclusive=inclusive, policy="LRU")
    assert results(h, [(R, 0x00), (R, 0x20), (R, 0x00)]) == ["MEMACC", "MEMACC", expected_last]


def test_sc1_counts_add_up_and_sequential_scan():
    # 64-byte lines, 25,000 reads of 8 bytes over 200,000 bytes -> 3,125 distinct lines.
    # Each line: first read misses, next 7 hit L1. So 3,125 mem, 21,875 L1 hits.
    h = Hierarchy(line_size=64, l1_ways=8, l1_size=32 * 1024, l2_ways=8, l2_size=256 * 1024)
    c = h.run((R, a) for a in range(0, 200_000, 8))
    assert c.accesses == 25_000
    assert c.mem == 3_125
    assert c.l1_hit == 21_875
    assert c.l2_hit == 0


def test_sc1_deterministic():
    trace = [(R if i % 3 else W, (i * 2654435761) % 65536) for i in range(5000)]
    a = Hierarchy(32, 2, 1024, 4, 8192, policy="FIFO").run(trace)
    b = Hierarchy(32, 2, 1024, 4, 8192, policy="FIFO").run(trace)
    assert a == b


@pytest.mark.parametrize("kw", [
    dict(line_size=24, num_ways=1, data_size=64),          # not a power of two
    dict(line_size=16, num_ways=8, data_size=64),          # 4 lines < 8 ways
    dict(line_size=16, num_ways=1, data_size=64, policy="RR"),  # random policy not allowed
])
def test_sc1_invalid_config_rejected(kw):
    with pytest.raises(ValueError):
        Cache(**kw)
