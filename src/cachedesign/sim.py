"""Two-level cache simulator: the deterministic ground of the project.

Adapted from my MMS hw1 cache simulator (cache_sim.py). Behaviour kept from hw1:
- one line (block) size shared by L1 and L2
- reads allocate in L1 and L2; writes are write-no-allocate (a write miss goes to memory)
- optional inclusive L2: a block evicted from L2 is invalidated in L1
Changes for the project:
- callable API (no files): Hierarchy(...).run(trace) -> Counts
- replacement policy "LRU" (hw1 behaviour) or "FIFO"
- input validation; pure Python, no randomness -> deterministic
"""
from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
from typing import Iterable

POLICIES = ("LRU", "FIFO")


def _is_pow2(n: int) -> bool:
    return n > 0 and (n & (n - 1)) == 0


class Cache:
    """One set-associative cache level. Stores block addresses only."""

    def __init__(self, line_size: int, num_ways: int, data_size: int, policy: str = "LRU") -> None:
        if policy not in POLICIES:
            raise ValueError(f"policy must be one of {POLICIES}, got {policy!r}")
        if not (_is_pow2(line_size) and _is_pow2(num_ways) and _is_pow2(data_size)):
            raise ValueError("line_size, num_ways and data_size must be powers of two")
        num_lines = data_size // line_size
        if num_lines < num_ways:
            raise ValueError("data_size too small for the requested associativity")
        self.line_size = line_size
        self.num_ways = num_ways
        self.data_size = data_size
        self.policy = policy
        self.num_sets = num_lines // num_ways
        # OrderedDict order = replacement order: first item is the next victim.
        self._sets: list[OrderedDict[int, None]] = [OrderedDict() for _ in range(self.num_sets)]

    def _set(self, block: int) -> OrderedDict[int, None]:
        return self._sets[block % self.num_sets]

    def contains(self, block: int) -> bool:
        return block in self._set(block)

    def touch(self, block: int) -> None:
        """Record a hit. LRU moves the block to most-recent; FIFO keeps insertion order."""
        if self.policy == "LRU":
            self._set(block).move_to_end(block)

    def insert(self, block: int) -> int | None:
        """Insert a block; return the evicted block address, if any."""
        s = self._set(block)
        if block in s:
            self.touch(block)
            return None
        evicted = None
        if len(s) >= self.num_ways:
            evicted, _ = s.popitem(last=False)
        s[block] = None
        return evicted

    def remove(self, block: int) -> bool:
        s = self._set(block)
        if block in s:
            del s[block]
            return True
        return False


@dataclass
class Counts:
    l1_hit: int = 0
    l2_hit: int = 0
    mem: int = 0
    # Every L1 miss, by kind (SC2). Read misses use the 3C model; write misses never allocate.
    l1_compulsory: int = 0      # read miss on a block never read before
    l1_capacity: int = 0        # read miss that a fully associative LRU L1 of the same size would also have
    l1_conflict: int = 0        # every other read miss: caused by set mapping (or inclusive back-invalidation)
    l1_write_miss: int = 0      # write miss (write-no-allocate)

    @property
    def accesses(self) -> int:
        return self.l1_hit + self.l2_hit + self.mem

    def as_dict(self) -> dict[str, int]:
        return {"l1_hit": self.l1_hit, "l2_hit": self.l2_hit, "mem": self.mem,
                "l1_miss_kinds": {"compulsory": self.l1_compulsory, "capacity": self.l1_capacity,
                                  "conflict": self.l1_conflict, "write": self.l1_write_miss}}


class Hierarchy:
    """L1 + L2. Use run(trace) where trace is an iterable of (op, address), op in {'R','W'}."""

    def __init__(self, line_size: int, l1_ways: int, l1_size: int, l2_ways: int, l2_size: int,
                 inclusive: bool = True, policy: str = "LRU") -> None:
        self.line_size = line_size
        self.inclusive = inclusive
        self.l1 = Cache(line_size, l1_ways, l1_size, policy)
        self.l2 = Cache(line_size, l2_ways, l2_size, policy)

    def _insert_l2(self, block: int) -> None:
        evicted = self.l2.insert(block)
        if evicted is not None and self.inclusive:
            self.l1.remove(evicted)

    def read(self, address: int) -> str:
        block = address // self.line_size
        if self.l1.contains(block):
            self.l1.touch(block)
            return "L1HIT"
        if self.l2.contains(block):
            self.l2.touch(block)
            self.l1.insert(block)
            return "L2HIT"
        self._insert_l2(block)
        self.l1.insert(block)
        return "MEMACC"

    def write(self, address: int) -> str:
        block = address // self.line_size
        if self.l1.contains(block):
            self.l1.touch(block)
            if self.l2.contains(block):
                self.l2.touch(block)
            return "L1HIT"
        if self.l2.contains(block):
            self.l2.touch(block)
            return "L2HIT"
        return "MEMACC"  # write-no-allocate

    def access(self, op: str, address: int) -> str:
        if op == "R":
            return self.read(address)
        if op == "W":
            return self.write(address)
        raise ValueError(f"op must be 'R' or 'W', got {op!r}")

    def run(self, trace: Iterable[tuple[str, int]]) -> Counts:
        """Run a trace; count hits per level and classify every L1 miss (SC1, SC2)."""
        c = Counts()
        seen: set[int] = set()                       # blocks ever brought in by a read
        fa: OrderedDict[int, None] = OrderedDict()   # shadow fully associative LRU L1, same number of lines
        fa_lines = self.l1.data_size // self.l1.line_size
        for op, address in trace:
            block = address // self.line_size
            in_fa = block in fa
            r = self.access(op, address)
            if r == "L1HIT":
                c.l1_hit += 1
            else:
                if r == "L2HIT":
                    c.l2_hit += 1
                else:
                    c.mem += 1
                if op == "W":
                    c.l1_write_miss += 1
                elif block not in seen:
                    c.l1_compulsory += 1
                elif not in_fa:
                    c.l1_capacity += 1
                else:
                    c.l1_conflict += 1
            # update the shadow cache: reads allocate, writes only refresh (write-no-allocate)
            if in_fa:
                fa.move_to_end(block)
            elif op == "R":
                if len(fa) >= fa_lines:
                    fa.popitem(last=False)
                fa[block] = None
            if op == "R":
                seen.add(block)
        return c
