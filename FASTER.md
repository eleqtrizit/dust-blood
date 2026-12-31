# DustBlood performance optimization (`FASTER.md`)

## Overview

This document records the performance optimization pass on `dustb` (`dustblood` 0.1.0) from baseline commit `53a0460` to `9863390`.

Every candidate change went through a benchmark-gated commit-or-revert loop. A change landed only after passing all verification gates:

- `just lint` (`blood check` and `blood lint`)
- `just test` (94/94 unit tests)
- `just build` (release build)
- `just oracle` (69/69 differential oracle tests against `dust 1.2.8`)
- Exact byte-total parity with `dust 1.2.8` on `/usr/share` (`4956770304B` allocated disk usage and `4317814158B` apparent size)

## Test setup

All measurements ran under the same conditions:

- Target tree: `/usr/share` (~200k entries)
- Host: 32-core Linux machine
- Cache state: warm page and dentry cache
- Sampling: 1 warmup run followed by 5 interleaved timed runs per binary per case
- Binaries: release builds of `dust 1.2.8` (`cargo build --release`) and `dustb 0.1.0` (`blood build --release`)
- Parity check: `-j -d 0 -o b` exact byte totals

## Baseline thread sweep

Before editing code, we swept `-T` at baseline commit `53a0460` (`target/dustblood -P /usr/share`, 1 warmup + 5 runs) to measure scaling across worker counts.

| Threads (`-T`) | Median (ms) | Min (ms) | Max (ms) |
|---:|---:|---:|---:|
| 4 | 320.6 | 318.1 | 324.0 |
| 8 | 226.1 | 223.1 | 232.5 |
| 12 | 197.4 | 194.1 | 201.4 |
| 16 | 185.1 | 182.3 | 190.5 |
| 24 | 172.2 | 168.5 | 173.3 |
| 32 | 166.8 | 164.7 | 172.3 |

Wall time dropped monotonically up to 32 threads, establishing `-T 32` as the fastest default on this host.

## Optimization log

Each optimization was benchmarked against its immediate predecessor on `/usr/share` (1 warmup + 5 interleaved runs, median ms).

| Opt | Commit / Status | Default (`-P`) | Apparent (`-P -s`) | Single-thread (`-P -T 1`) |
|---|---|---:|---:|---:|
| 1 | `3504606` (kept) | 169.0 -> 146.1 (-13.6%) | 156.4 -> 127.5 (-18.5%) | 870.7 -> 845.0 (-3.0%) |
| 2 | `afd4923` (kept) | 147.7 -> 147.0 | 130.4 -> 132.2 | 849.5 -> 849.6 |
| 3 | Skipped | N/A | N/A | N/A |
| 4 (v1) | Reverted | 149.9 -> 195.5 | 131.0 -> 189.5 | 849.1 -> 843.8 |
| 4 (v2) | Reverted | 148.0 -> 149.7 | 129.6 -> 127.7 | 844.6 -> 843.1 |
| 5 | `9863390` (kept) | 144.4 -> 140.5 (-2.7%) | 130.1 -> 124.0 (-4.7%) | 861.3 -> 848.1 (-1.5%) |

### Opt 1: Skip `clean_inodes` dedup and sort for single-link files (`3504606`, kept)

- Files: `src/walker.blood`, `src/walker_tests.blood`
- Change: Checked `st_nlink > 1` before recording `inode_device` on regular files when `-L` and `-x` are inactive. Partitioned single-link files out of `clean_inodes` sorting and hashing, skipped sorting in apparent-size mode, and moved `path` into `Node` in `node_from_meta`.
- Result: Largest gain of the pass, cutting 13.6% in default mode, 18.5% in apparent-size mode, and 3.0% single-threaded.

### Opt 2: Batch progress updates via `progress_record_batch` (`afd4923`, kept)

- Files: `src/progress.blood`, `src/progress_tests.blood`, `src/walker.blood`
- Change: Replaced the per-file atomic `fetch_add` loop in `scan_directory` with a single `progress_record_batch` call per directory.
- Result: Neutral on non-TTY medians (default 147.7 -> 147.0 ms, apparent 130.4 -> 132.2 ms, single-threaded 849.5 -> 849.6 ms) and tighter spread on TTY progress (148.0 -> 148.4 ms median, min 145.6 -> 143.5 ms, max 152.3 -> 149.7 ms). Kept to eliminate per-entry atomic contention on large directories.

### Opt 3: Lower default worker cap (skipped)

- Change: Considered lowering the default parallel worker cap below the host CPU count.
- Result: Skipped without editing code because the baseline `-T` sweep showed `-T 32` outperformed 4, 8, 12, 16, and 24 threads.

### Opt 4: Per-worker local LIFO stack and work sharing (reverted)

- Change: Added a per-worker local LIFO stack with work sharing in `walk_single_root_par`.
- Result: Reverted. In v1, hoarding subtrees locally starved other workers and regressed default mode from 149.9 ms to 195.5 ms and apparent mode from 131.0 ms to 189.5 ms. In v2, tuning sharing brought medians back to noise (148.0 -> 149.7 ms default, 129.6 -> 127.7 ms apparent) with higher run-to-run variance.

### Opt 5: Relative `openat`, local first-child continuation, and batched atomics (`9863390`, kept)

- Files: `src/walker.blood`
- Change: Kept parent `DirFd` handles open within an fd budget (64 in `-T 1`, at most 2 per worker in parallel) to open child directories via 1-component `open_dir_at_bytes` sliced from `raw_path`. Continued the first child directory locally in parallel workers and batched `next_dir_id` and `in_flight` atomic updates.
- Result: Improved all three modes: default -2.7% (144.4 -> 140.5 ms), apparent -4.7% (130.1 -> 124.0 ms), and single-threaded -1.5% (861.3 -> 848.1 ms).

## Final benchmark: `dust 1.2.8` vs `dustb 0.1.0`

Measured at `9863390` (`~/.local/bin/dustb`) against release `dust 1.2.8` on `/usr/share` (1 warmup + 5 interleaved runs).

| Case | `dust 1.2.8` median (min..max) ms | `dustb 0.1.0` median (min..max) ms | `dustb` vs `dust` | Byte parity (`-j -d 0 -o b`) |
|---|---:|---:|---:|---|
| `-P /usr/share` | 156.1 (148.9..163.8) | 149.7 (146.4..151.0) | 4.1% faster (1.04x) | `4956770304B` match |
| `-P -s /usr/share` | 130.8 (129.1..142.0) | 126.2 (125.3..133.3) | 3.5% faster (1.04x) | `4317814158B` match |
| `-P -T 1 /usr/share` | 1036.0 (1022.3..1092.8) | 851.2 (834.8..866.6) | 17.8% faster (1.22x) | `4956770304B` match |

`dustb 0.1.0` is faster than `dust 1.2.8` across all three cases with tighter parallel spreads and exact byte-total parity.

## Current limiter and remaining headroom

### Named limiter

Parallel wall time is bounded by two factors:

1. Kernel VFS metadata syscalls (`openat`, `getdents64`, `fstatat`) across roughly 200k entries, where kernel dcache and VFS lock contention cap scaling to 5.7x on 32 cores (851.2 ms single-threaded vs 149.7 ms parallel).
2. Serial post-walk work: assembling the `Node` tree, running `clean_inodes` deduplication on directories and hardlinks (which accounts for the 23.5 ms gap between `-P` at 149.7 ms and `-P -s` at 126.2 ms), and running `aggregate.get_biggest`.

### Remaining optimization headroom

- Overlap or parallelize post-walk tree assembly and directory/hardlink `clean_inodes` deduplication to close the 23.5 ms gap between default and apparent-size modes.
- Reduce allocations and sorting work inside `clean_inodes` for directories and multi-link files.
- In `-f` (filecount) mode without `-L` or metadata filters, synthesize `(ino, parent_dev)` from `getdents64` directory entries and cached parent `st_dev` to avoid per-file `fstatat` syscalls.

## Round 2: Logic optimizations (`482029a` to `573f601`)

Round 2 eliminated post-walk full-tree passes, deferred string allocation past `fstatat`, folded unshowable single-link leaf files during scanning, and replaced eager arena copying with lazy expansion. Every commit passed `just lint`, `just test` (94/94), `just build`, `just oracle` (69/69), and exact byte-total parity on `/usr/share`.

### Round 2 optimization log

Each optimization was benchmarked against its immediate predecessor on `/usr/share` (1 warmup + 5 interleaved runs, median ms).

| Opt | Commit / Status | Default (`-P`) | Apparent (`-P -s`) | Single-thread (`-P -T 1`) | Only-dir (`-P -D`) |
|---|---|---:|---:|---:|---:|
| 6 | `397709e` (kept) | 199.8 -> 150.5 (-24.7%) | 174.9 -> 154.9 (-11.4%) | 916.2 -> 864.0 (-5.7%) | N/A |
| 7 | `9f6197e` (kept) | 105.9 -> 81.9 (-22.7%) | 101.5 -> 67.3 (-33.7%) | 871.0 -> 829.8 (-4.7%) | 114.6 -> 51.9 (-54.7%) |
| 8 | `573f601` (kept) | 94.2 -> 80.4 (-14.7%) | 80.8 -> 69.5 (-14.0%) | 817.8 -> 816.7 (-0.1%) | 55.0 -> 52.1 (-5.1%) |

#### Opt 6: Track `subtree_has_hardlink`, roll up sizes in walk, and skip `clean_inodes` on clean subtrees (`397709e`, kept)

- Files: `src/types.blood`, `src/platform.blood`, `src/walker.blood`
- Change: Added `is_hardlink` to `EntryMeta` and `subtree_has_hardlink` to `Node`. Rolled up directory sizes bottom-up during `assemble_dir_tree` and `walk_single_root_seq` in apparent-size mode and single-root non-follow walks without `-m`. Skipped `clean_inodes` completely in apparent-size mode and when `!root.subtree_has_hardlink`; otherwise ran `clean_inodes_hardlinks_only` to prune clean subtrees and skip directory inode hashing. Kept full `clean_inodes` for multi-root walks and `-L`.
- Result: Cut default mode by 24.7%, apparent-size mode by 11.4%, and single-threaded mode by 5.7%.

#### Opt 7: Defer path decoding after `fstatat` and fold unshowable single-link files (`9f6197e`, kept)

- Files: `src/walker.blood`, `src/main.blood`
- Change: Deferred `decode_utf8_lossy` and `join_child_path` until after `fstatat_in` when no `-X` ignore-directory filter is active. Added optional `WalkOptions` hints (`prune_only_dir` and `max_kept_files_per_dir`) set by `main.blood` when `-t`, `-F`, and `-m` are inactive. Under `-D` (at `depth > 0`), folded every `st_nlink == 1` file straight into the parent directory without allocating strings or `Node`. Under normal mode, maintained a reusable per-worker top-K min-heap of `st_nlink == 1` file sizes per directory and folded strictly smaller files (`size < kth_min`) before decoding names or allocating `Node`s.
- Result: Cut default mode by 22.7%, apparent-size mode by 33.7%, single-threaded mode by 4.7%, and `-D` mode by 54.7%, with zero-byte stdout diff against `dust 1.2.8` on `/usr/share`.

#### Opt 8: Lazy `LazyNode` expansion in `aggregate.get_biggest` (`573f601`, kept)

- Files: `src/aggregate.blood`
- Change: Replaced eager recursive `insert_into_arena` copying of the entire `Node` tree with `LazyNode` expansion inside `always_add_children`, materializing only direct children of the root and popped heap nodes (~20 to 30 directories).
- Result: Cut default mode by 14.7%, apparent-size mode by 14.0%, `-D` mode by 5.1%, and single-threaded mode by 0.1%.

### Round 2 final benchmark: `dust 1.2.8` vs `dustb 0.1.0`

Measured at `573f601` (`~/.local/bin/dustb`) against release `dust 1.2.8` on `/usr/share` (1 warmup + 5 interleaved runs).

| Case | `dust 1.2.8` median (min..max) ms | `dustb 0.1.0` median (min..max) ms | `dustb` vs `dust` | Byte parity (`-j -d 0 -o b`) |
|---|---:|---:|---:|---|
| `-P /usr/share` | 154.7 (150.7..156.7) | 72.2 (71.5..74.0) | 53.3% faster (2.14x) | `4956770304B` match |
| `-P -s /usr/share` | 136.3 (126.8..142.8) | 64.4 (64.2..66.0) | 52.7% faster (2.12x) | `4317814158B` match |
| `-P -T 1 /usr/share` | 1035.4 (1028.4..1037.9) | 767.0 (759.6..775.0) | 25.9% faster (1.35x) | `4956770304B` match |
| `-P -D /usr/share` | 152.1 (145.1..161.4) | 46.0 (45.3..46.1) | 69.7% faster (3.30x) | `4956770304B` match |

### Round 2 named limiter

With post-walk tree copying, clean-subtree deduplication, and unshowable leaf allocations removed, wall time is now bounded by:

1. Kernel VFS metadata syscalls (`openat`, `getdents64`, `fstatat`) across ~200k entries, scaling 10.6x on 32 cores (767.0 ms single-threaded vs 72.2 ms parallel, and 46.0 ms under `-D`).
2. Residual `assemble_dir_tree` sorting and top-K kept-file merging (~26 ms gap between `-P` at 72.2 ms and `-P -D` at 46.0 ms, where `-D` keeps zero `st_nlink == 1` files below depth 0).
