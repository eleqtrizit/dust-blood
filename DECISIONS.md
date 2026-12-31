# Architectural Decisions (`DECISIONS.md`)

## 1. Use `std.os.Libc` (`CStat` / `DirFd` / `DirCursor`) with `ffi: Ffi {}`, zero custom C

Blood's high-level `std.sys.Stat` does not expose `st_blocks` (allocated 512-byte blocks) or `st_atime`, both required by `dust`. However, Blood's standard library already binds `lstat`, `stat`, `fstatat`, `statx`, `getdents64` (`std.os.DirCursor`), `readlinkat`, `ioctl(TIOCGWINSZ)` (`std.os.term_winsize`), and `isatty` in `std.os.Libc` and `std.sys.CStat` accessors (`std.sys.stat_blocks`, `stat_size`, `stat_dev`, `stat_ino`, `stat_nlink`, `stat_mode`, `stat_mtime`, `stat_atime`, `stat_ctime`).

Declaring `ffi: Ffi {}` in `package.blood` enables `std.os.Libc` with zero custom C code, zero external C libraries, and full thread-safety (`std.os.Libc` is `shareable` for `std.tasks.PoolTasks` workers).

## 2. Isolate all OS/FFI calls in `src/platform.blood`

Keeping every `std.os.Libc` call behind `src/platform.blood` ensures `types.blood`, `format.blood`, `aggregate.blood`, and `display.blood` remain 100% pure and deterministic in unit tests without needing host syscalls.

## 3. Store `is_dir` and `is_file` directly on `Node`

Recording `is_dir` and `is_file` during the filesystem walk avoids redundant `stat` syscalls during top-N aggregation (`-D`, `-F`, `-t`, regex filtering) and keeps `src/aggregate.blood` completely pure.

## 4. Return `str` from `src/display.blood`

Returning formatted `str` from `render_tree`, `render_json`, and `format_errors` allows exact string-comparison unit tests for every layout mode (bars, reverse, screen reader, filetime, Unicode width truncation, ANSI colors, JSON). `src/main.blood` owns writing to stdout/stderr and handling `BrokenPipe`.

## 5. Single `namespace dustblood` across `src/*.blood`

Blood has no `import` statements; placing all internal modules in `namespace dustblood` lets sibling files reference shared types and functions directly by short name while preserving strict file-level ownership boundaries and the acyclic dependency DAG documented in `ARCH.md`.

## 6. Official Blood packages for regex and TOML

`regex` and `toml` are official pure Blood packages (`source: .Blood`, zero FFI/caps). Using them avoids reimplementing regex engines or TOML parsers while keeping the package capability footprint minimal.

## 7. Skip `clean_inodes` dedup and sort for `st_nlink == 1` regular files (`3504606`)

A regular file with a link count of 1 cannot be a hardlink duplicate. Skipping inode map insertion and post-walk sorting for `st_nlink == 1` regular files, combined with moving `path` in `node_from_meta`, cut median runtime on `/usr/share` from 169.0 ms to 146.1 ms under `-P` (-13.6%) and from 156.4 ms to 127.5 ms under `-P -s` (-18.5%).

## 8. Batch progress updates per directory (`afd4923`)

Updating progress atomics per file creates unnecessary cache-line contention across worker threads. Replacing per-file updates with a single `progress_record_batch` call per directory removes atomic churn while keeping live stderr progress reporting accurate.

## 9. Relative `openat` and local first-child continuation (`9863390`)

Opening child directories from full path strings forces the kernel to re-walk the path prefix on every directory. `open_dir_at_bytes` opens child directories relative to the parent `DirFd` (sliced from `raw_path`, with a descriptor budget of 64 sequential or at most 2 per parallel worker). Continuing directly into the first child directory locally and batching `next_dir_id` and `in_flight` updates reduces channel traffic. Together, these changes reduced `/usr/share` median runtime from 144.4 ms to 140.5 ms under `-P` (-2.7%) and from 130.1 ms to 124.0 ms under `-P -s` (-4.7%).

## 10. Track `subtree_has_hardlink` to skip `clean_inodes` on clean subtrees (`397709e`)

Most subtrees contain no hardlinks at all. Rolling up directory sizes during the walk and propagating a `subtree_has_hardlink` flag lets `clean_inodes_hardlinks_only` skip entire clean subtrees and bypass inode deduplication under `-s` (apparent size). On `/usr/share`, this cut median runtime from 199.8 ms to 150.5 ms under `-P` (-24.7%), 174.9 ms to 154.9 ms under `-P -s` (-11.4%), and 916.2 ms to 864.0 ms under `-P -T 1` (-5.7%).

## 11. Defer path decoding and fold unshowable `st_nlink == 1` leaf files (`9f6197e`)

UTF-8 lossy decoding and child path joining are wasted work for leaf files that can never appear in the top-N output. Deferring `decode_utf8_lossy` and `join_child_path` until after `fstatat_in` avoids allocating strings for skipped entries. When `depth > 0` and only directories are shown (`prune_only_dir`) or when keeping only the largest files per directory via a reusable top-K min-heap, unshowable `st_nlink == 1` leaf files fold directly into their parent directory size. On `/usr/share`, this reduced median runtime from 105.9 ms to 81.9 ms under `-P` (-22.7%), 101.5 ms to 67.3 ms under `-P -s` (-33.7%), and 114.6 ms to 51.9 ms under `-P -D` (-54.7%).

## 12. Lazy `LazyNode` expansion in `aggregate.blood` (`573f601`)

`aggregate.get_biggest` previously copied the entire walked tree into an arena before running top-N selection. Replacing that eager copy with `LazyNode` entries that expand children on demand when popped from the max-heap avoids touching unvisited branches. On `/usr/share`, this reduced median runtime from 94.2 ms to 80.4 ms under `-P` (-14.7%) and from 80.8 ms to 69.5 ms under `-P -s` (-14.0%).

## 13. Rejected: per-worker LIFO local-stack hoarding in `walk_single_root_par`

We tested giving each parallel worker a private LIFO stack with work sharing to reduce shared channel contention. In v1, workers hoarded large subtrees and starved other threads, regressing `-P /usr/share` median runtime from 149.9 ms to 195.5 ms. A gentler v2 sharing threshold was noise-neutral (148.0 ms to 149.7 ms) with higher run-to-run variance. We reverted the change in favor of the shared channel plus local first-child continuation (Decision 9).
