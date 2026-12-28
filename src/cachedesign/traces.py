"""The four workloads (docs/spec.md, Boundary): deterministic memory-access traces.

A trace is a tuple of (op, address) pairs, op "R" (read) or "W" (write), addresses in bytes.
Fixed sizes and a fixed seed: the same trace every time, on every machine.
"""
from __future__ import annotations

import random
from functools import lru_cache

WORD = 8  # bytes per double


def matmul_naive(n: int = 48) -> tuple:
    """C += A @ B, i-j-k order. C is read then written (read-modify-write)."""
    A, B, C = 0x100000, 0x200000, 0x300000
    t = []
    for i in range(n):
        for j in range(n):
            for k in range(n):
                t.append(("R", A + (i * n + k) * WORD))
                t.append(("R", B + (k * n + j) * WORD))
            t.append(("R", C + (i * n + j) * WORD))
            t.append(("W", C + (i * n + j) * WORD))
    return tuple(t)


def matmul_blocked(n: int = 48, bs: int = 8) -> tuple:
    """C += A @ B with bs x bs blocking."""
    A, B, C = 0x100000, 0x200000, 0x300000
    t = []
    for ii in range(0, n, bs):
        for jj in range(0, n, bs):
            for kk in range(0, n, bs):
                for i in range(ii, ii + bs):
                    for j in range(jj, jj + bs):
                        for k in range(kk, kk + bs):
                            t.append(("R", A + (i * n + k) * WORD))
                            t.append(("R", B + (k * n + j) * WORD))
                        t.append(("R", C + (i * n + j) * WORD))
                        t.append(("W", C + (i * n + j) * WORD))
    return tuple(t)


def stencil2d(n: int = 128, sweeps: int = 2) -> tuple:
    """5-point stencil, reads SRC, writes DST."""
    SRC, DST = 0x400000, 0x500000
    t = []
    for _ in range(sweeps):
        for i in range(1, n - 1):
            for j in range(1, n - 1):
                for di, dj in ((0, 0), (-1, 0), (1, 0), (0, -1), (0, 1)):
                    t.append(("R", SRC + ((i + di) * n + (j + dj)) * WORD))
                t.append(("W", DST + (i * n + j) * WORD))
    return tuple(t)


def linked_list(nodes: int = 8192, node_bytes: int = 64, passes: int = 3, seed: int = 0) -> tuple:
    """Pointer chase through nodes in a shuffled (fixed-seed) order."""
    BASE = 0x600000
    order = list(range(nodes))
    random.Random(seed).shuffle(order)
    t = []
    for _ in range(passes):
        for idx in order:
            t.append(("R", BASE + idx * node_bytes))       # next pointer
            t.append(("R", BASE + idx * node_bytes + 8))   # payload
    return tuple(t)


@lru_cache(maxsize=1)
def workloads() -> dict:
    """All four workloads, built once per process."""
    return {
        "matmul_naive": matmul_naive(),
        "matmul_blocked": matmul_blocked(),
        "stencil2d": stencil2d(),
        "linked_list": linked_list(),
    }
