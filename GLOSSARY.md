# Glossary — Agentic Cache Hierarchy Design

| Term | Meaning in this project | Avoid |
|---|---|---|
| **Cache** | Small fast memory between the CPU and main memory. Here: L1 and L2. | "buffer", "RAM" |
| **L1 / L2** | First (closest, smallest, fastest) and second cache level. Inclusive hierarchy. | "level-one memory" |
| **Block (cache line)** | Unit of data moved between levels, in bytes (32/64/128). | "page", "word" |
| **Set** | Group of lines an address can map to. `sets = size / (block × ways)`. | |
| **Associativity (ways)** | Number of lines per set. 1 = direct-mapped; sets = 1 = fully associative. | "slots" |
| **Replacement policy** | Rule for which line to evict in a full set: LRU or FIFO. | "RR" (random — not allowed) |
| **Hit / Miss** | Access found / not found at a level. Counts come only from the ground. | "estimated hits" |
| **Miss rate** | misses ÷ accesses at that level (local miss rate unless stated "global"). | "hit ratio" without saying local/global |
| **Compulsory miss** | Read miss on a block never read before. Classified by the ground (`l1_miss_kinds`). | "cold-start error" |
| **Capacity miss** | Read miss that a fully associative LRU L1 of the same size would also have. Classified by the ground. | |
| **Conflict miss** | Any other read miss: too many blocks in one set (or inclusive back-invalidation). Classified by the ground. | "collision" |
| **Write miss** | A write to a block not in L1; it goes to memory and allocates nothing (write-no-allocate). | |
| **Hit time** | Cycles for a hit at a level, from our latency model (grows with size and ways). | "speed" |
| **Miss penalty** | Cycles to fetch from the next level (L2 hit time, or memory latency). | |
| **AMAT** | Average memory access time = `HT_L1 + MR_L1 × (HT_L2 + MR_L2 × T_mem)`. The objective; lower is better. | "performance", "speed score" |
| **Capacity budget** | Maximum L1 + L2: 520 KB. Over budget = refused, never evaluated. | "soft limit" |
| **Workload** | One deterministic memory-access trace: matmul_naive, matmul_blocked, stencil2d, linked_list. | "benchmark run", "test" |
| **Trace** | Ordered list of (address, load/store) produced by our generator code. | |
| **Configuration** | One full design: L1 and L2 size, ways, block size, policy. | "setup" |
| **Evaluation** | One ground call on one configuration over all workloads. Counted against the evaluation budget. | "try", "guess" |
| **Evaluation budget** | Max number of evaluations per run. Same for agent, grid and random baselines. | |
| **Ground** | `cachedesign` (own simulator + traces + latency model), behind the MCP tool `evaluate_design`. Deterministic, no LLM. | "the model" (that means the LLM) |
| **Run ID** | `run_id` of one call to `evaluate_design`, written in `runs/calls.jsonl`; every reported number cites one. | |
| **Baseline** | Grid search or random search with the same evaluation budget. | |
