"""SC2: the kind of every L1 miss. Every expected value is worked out by hand in the comment."""
from cachedesign.sim import Hierarchy
from cachedesign.traces import workloads

R, W = "R", "W"


def h(l1_ways, l1_size, **kw):
    # 16-byte lines; L2 = 64 lines, 4-way: never evicts in these tiny tests.
    return Hierarchy(line_size=16, l1_ways=l1_ways, l1_size=l1_size, l2_ways=4, l2_size=1024, **kw)


def kinds(c):
    return (c.l1_compulsory, c.l1_capacity, c.l1_conflict, c.l1_write_miss)


def test_sc2_first_reads_are_compulsory():
    # Three different blocks, each read once: 3 compulsory misses, nothing else.
    c = h(2, 64).run([(R, 0x00), (R, 0x10), (R, 0x20)])
    assert kinds(c) == (3, 0, 0, 0)


def test_sc2_conflict_miss():
    # L1: 2 lines, direct mapped (2 sets). Blocks 0 (0x00) and 2 (0x20) share set 0.
    # A fully associative L1 with 2 lines would keep both, so the third access is a CONFLICT miss.
    c = h(1, 32).run([(R, 0x00), (R, 0x20), (R, 0x00)])
    assert kinds(c) == (2, 0, 1, 0)


def test_sc2_capacity_miss():
    # L1: 2 lines, 2-way = 1 set (already fully associative). A, B, C, then A again:
    # C evicts A (LRU) in the real L1 AND in the shadow L1 -> a CAPACITY miss.
    c = h(2, 32).run([(R, 0x00), (R, 0x10), (R, 0x20), (R, 0x00)])
    assert kinds(c) == (3, 1, 0, 0)


def test_sc2_write_miss_is_its_own_kind():
    # A write to a block not in L1 is a write miss (write-no-allocate), not compulsory.
    c = h(2, 64).run([(W, 0x40), (W, 0x40)])
    assert kinds(c) == (0, 0, 0, 2)


def test_sc2_kinds_add_up_to_the_l1_misses_on_every_workload():
    # compulsory + capacity + conflict + write = L1 misses = L2 hits + memory accesses.
    for trace in workloads().values():
        c = Hierarchy(64, 2, 8 * 1024, 8, 256 * 1024, inclusive=True, policy="FIFO").run(trace)
        assert sum(kinds(c)) == c.l2_hit + c.mem
