# Blood Toolchain and Standard Library Capabilities for `dustblood`

Verified against the local Blood toolchain on Linux x86_64.

## 1. Installed Toolchain and Commands

- **Compiler binary:** `/home/agustin/.local/bin/blood`
- **Version:** `blood 0.0.28 (#de7e0ab5, store vintage #b6a0044a)` (default toolchain)
- **Host C compiler:** Ubuntu `clang 18.1.3` (`x86_64-pc-linux-gnu`; Blood requires Clang 16+)
- **End-to-end verification:** `blood new`, `blood check`, `blood test`, `blood lint`, and `blood build` all run and pass cleanly on this host.

### Core CLI Commands

| Purpose | Command |
|---|---|
| Create package | `blood new [PATH] --name dustblood` |
| Typecheck and ownership check | `blood check` |
| Run tests (dev / release / filter / list) | `blood test`, `blood test --release`, `blood test -k TEXT`, `blood test --list` |
| Lint | `blood lint` (`--fix`, `--dead`) |
| Build executable (dev / release) | `blood build dustblood.main --dev -o target/dustblood` / `blood build dustblood.main -o target/dustblood` |
| Build and run | `blood run dustblood.main -- [ARGS...]` |
| Add official package | `blood pkg add <name> [--caps ...] [--allow-ffi]` (`--dry-run` to preview) |
| Inspect stdlib or package APIs | `blood map --sig 'std.sys.*'`, `blood show std.os.DirFd` |
| Benchmark and profile | `blood bench`, `blood profile dustblood.main` |

### Manifest Format (`package.blood`)

Blood uses `package.blood` (one per package) and optionally `workspace.blood` (`Workspace { members: ["..."] }`).

```blood
Package {
    name: "dustblood"
    version: "0.1.0"
    entry: "dustblood.main"
    ffi: Ffi {}
    deps: [
        Dep { name: "regex", source: .Blood }
        Dep { name: "toml", source: .Blood }
        Dep { name: "walk", source: .Blood, caps: [.Env, .Fs], allow_ffi: true }
    ]
}
```

Key manifest rules:
- Using `std.os.Libc` (needed for `st_blocks`, `st_atime`, `DirFd`, `DirCursor`, `fstatat`, `statx`) requires `ffi: Ffi {}` in `package.blood`. No custom C sources or external libraries are needed.
- Official `.Blood` packages fetch at the compiler's `v0.0.28` tag and lock into `package.lock`.
- `caps` is optional for local root packages (omitted allows all local capabilities). External deps require explicit `caps` and `allow_ffi: true` when they use host services or `std.os.Libc`.

---

## 2. Capability Audit for `dust`

### CLI Argument Parsing and Environment Variables

- **CLI parsing (`std` built-in `cli`):** `@derive(cli.Command)` provides declarative parsing comparable to Rust's `clap` derive.
  - Supported `@cli.Command(...)` keys: `name`, `about`, `version`, `after_help`, `positional`, `flag`, `count`, `short`, `long`, `alias`, `negatable`, `negate`, `last_wins`, `exclusive`, `arity`, `default_missing`, `delimiter`, `allow_hyphen_values`, `env`, `require`, `conflicts`, `value_name`, `help`, `default`, `hidden`, `section`.
  - Entry helpers: `cli.parse<T>(args)`, `cli.parse_bytes<T>(args)`, `cli.parse_self<T>()`, `cli.run<T>(body)`, `cli.run_as<T>(name, version, body)`.
  - Low-level builder API also exists (`cli.root`, `cli.arg`, `cli.Spec`, `cli.Matches`, `cli.texts`, `cli.count_hits`) for any edge cases `@derive(cli.Command)` does not express cleanly (for example, complex mutual exclusions or custom help layout).
  - Non-UTF-8 operands are supported via `std.path.OsPath` and `cli.RawOperand` / `cli.parse_bytes`.
- **Environment variables (`std.sys.Env` / `std.os`):**
  - `std.sys.Env.var(name: str) -> Option<str>` (strict UTF-8)
  - `std.sys.Env.var_bytes(name: str) -> Option<std.bytes.Bytes>` (lossless raw bytes)
  - `std.sys.Env.arg(i: u64) -> Option<str>`, `std.os.args() -> Vec<str>` (index `0` is the first argument, not `argv[0]`; `argv[0]` is `std.sys.Env.arg0_bytes()` or `std.sys.Process.self_path()`).
  - `std.sys.Env` is included in `std.sys.Host` (no `Libc` needed).

### Filesystem APIs

Blood provides two tiers of filesystem APIs. For `dust`, the **`std.os` + `std.sys.CStat` / `std.os.StatxBuf`** tier is the right choice because `std.sys.Stat` omits `st_blocks` and `st_atime`.

#### High-level (`std.sys.Fs`, in `std.sys.Host`, no FFI)
- `std.sys.Fs.stat(path)` / `std.sys.Fs.lstat(path)` -> `std.sys.Stat` (`kind: FileKind`, `len`, `modified`, `changed`, `inode`, `inode_hi`, `dev`, `mode`, `nlink`).
  - **Gap in `std.sys.Stat`:** Does **not** expose `st_blocks` (512-byte allocated disk blocks) or `st_atime` (access time).
- `std.sys.Fs.list(dir)` -> `Vec<std.sys.DirEntry>` (`name: str`, `kind: FileKind`, `hidden: bool`), sorted, skips non-UTF-8 names.
- `std.sys.Fs.list_lossless(dir)` -> `std.os.DirListing { entries, invalid }`.
- `std.sys.Fs.read_text(path)`, `std.sys.Fs.read(path)`, `std.sys.Fs.exists(path)`, `std.sys.Fs.read_link(path)`, `std.sys.Fs.resolve(path)`.

#### Low-level POSIX (`std.os`, needs `std.os.Libc` + `ffi: Ffi {}`, zero custom C)
- **Stat / Lstat / Fstatat / Statx:**
  - `std.os.lstat(path: str) -> std.sys.CStat`
  - `std.os.lstat_bytes(path: [u8]) -> std.sys.CStat`
  - `std.os.stat_bytes(path: [u8]) -> std.sys.CStat` (follows symlinks)
  - `std.os.DirFd.fstatat(dir, rel, flags)` / `fstatat_bytes(dir, rel, flags)` / `fstatat_in(dir, buf, off, len, mut st, flags)` with `flags = std.os.AT_SYMLINK_NOFOLLOW` or `0`
  - `std.os.DirFd.statx_in(dir, buf, off, len, flags, mask, mut stx: std.os.StatxBuf)` on Linux using `STATX_BLOCKS | STATX_SIZE | STATX_INO | STATX_NLINK | STATX_TYPE | STATX_MTIME | STATX_BTIME` (plus `atime_sec`/`ctime_sec`/`dev_major`/`dev_minor` fields on `StatxBuf`)
- **All `CStat` field accessors (built into `std/sys/fs/stat.blood`):**
  - `std.sys.stat_blocks(st) -> i64` (512-byte `st_blocks`; multiply by 512 for allocated disk bytes)
  - `std.sys.stat_size(st) -> i64` (apparent `st_size`)
  - `std.sys.stat_dev(st) -> u64` (`st_dev`)
  - `std.sys.stat_ino(st) -> u64` (`st_ino`)
  - `std.sys.stat_nlink(st) -> u64` (`st_nlink`)
  - `std.sys.stat_mode(st) -> u16` (`st_mode`, file type + permissions)
  - `std.sys.stat_meta(st) -> std.sys.Stat` (includes `FileKind` classification: `.File`, `.Dir`, `.Symlink`, `.Other`)
  - `std.sys.stat_mtime(st)` / `std.sys.stat_atime(st)` / `std.sys.stat_ctime(st)` -> `std.os.Timespec { sec: i64, nsec: i64 }`
  - `std.sys.stat_birth(st) -> Option<std.os.Timespec>`
  - `std.sys.stat_uid(st) -> u32`, `std.sys.stat_gid(st) -> u32`
- **Directory reading (`readdir` / `getdents64`):**
  - `std.os.DirFd.open_dir(path)` / `open_dir_bytes(path)` / `open_dir_nofollow_bytes(path)` / `open_dir_at_bytes(dir, rel)` / `open_dir_at_nofollow_bytes(dir, rel)`
  - `std.os.DirCursor`: streaming zero-allocation cursor over `getdents64` / `__getdirentries64` into a reusable `std.bytes.Bytes` buffer, yielding `std.os.RawDirent { name_off, name_len, dtype, hidden, ino }` (skips `.` and `..`, handles arbitrary non-UTF-8 entry names).
  - `std.os.DirFd.list_dir(dir)` / `std.os.list_dir_lossless(path)` for simpler callers.
  - `std.os.DirFd.is_linux_kernfs(dir) -> bool` and `linux_fs_magic(dir) -> u64` (useful for detecting virtual filesystems like `/proc`, `/sys`).
- **Symlinks:**
  - `std.os.readlinkat(dir, name, mut buf)` / `std.sys.Fs.read_link(path)` / `std.sys.Fs.resolve(path)` / `std.os.physical_path(path)`.
- **Path manipulation (`std.path`):**
  - `std.path.join`, `parent`, `normalize`, `relative`, `file_name_in`, `extension_in`, `is_abs_in`, `is_under_in`, `trim_dir_in`, `resolve`.
  - `std.path.OsPath`: lossless OS-byte path type with `from_str`, `from_bytes`, `join`, `file_name`, `extension`, `file_stem`, `is_absolute`, `display_safe`, `Eq`, `Hash`, `Ord`.
- **Official `walk` package (`Dep { name: "walk", source: .Blood, caps: [.Env, .Fs], allow_ffi: true }`):**
  - Provides `walk.Glob` (glob pattern matching), `walk.Ignore` (`.gitignore` / custom ignore files), `walk.compute_fd_plan` (RLIMIT_NOFILE-aware worker/FD budgeting), `walk.StealWorker` / `walk.StealShared` (work-stealing parallel directory traversal over `DirFd`), and `walk.Options` (`one_file_system`, `max_depth`, `hidden`, `excludes`).
  - Note: `walk.Entry` does not carry `st_blocks`/inode/timestamps, so `dustblood` should either reuse `walk.Glob` + `walk.Ignore` + `walk.compute_fd_plan` alongside a custom `DirFd` + `DirCursor` + `fstatat`/`statx` parallel walker, or use `walk.StealWorker` as the traversal scheduler.

### Terminal and I/O

- **Stdout / stderr (`std.sys.Stdio`, in `std.sys.Host`):**
  - `std.sys.Stdio.write_out(bytes: [u8])` (and `write_out_no_sigpipe` to handle broken pipes cleanly without SIGPIPE termination)
  - `std.sys.Stdio.write_err_bytes(bytes: [u8])` and `std.sys.Stdio.eprintln(s: str)`
  - `std.sys.Stdio.read_in(mut buf: std.bytes.Bytes) -> u64` (for `-` / stdin path list if supported)
- **TTY detection (`isatty`):**
  - `std.sys.Stdio.is_tty(fd: i32) -> bool` (`0` stdin, `1` stdout, `2` stderr; in `std.sys.Host`).
- **Terminal width detection (`TIOCGWINSZ`):**
  - `std.sys.Tty.winsize(fd: std.os.Fd) -> std.sys.Winsize { rows: u16, cols: u16, x_pixels: u16, y_pixels: u16 }` (in `std.sys.Host`, uses `TIOCGWINSZ` on POSIX and Win32 Console API on Windows).
  - Also `std.os.term_winsize(fd: i32) -> std.sys.Winsize` (with `std.os.Libc`) so callers can pass raw fd `1` without wrapping/unwrapping a linear `std.os.Fd`.
- **ANSI colors and Unicode display width:**
  - `std.sys.ColorMode` (`Never`, `Always`, `Auto`) with `ColorMode.is_enabled(fd: i32)` (honors `NO_COLOR`, `FORCE_COLOR`, `CLICOLOR_FORCE`, and `is_tty`).
  - `std.sys.ColorDepth` (`Mono`, `C16`, `C256`, `Truecolor`).
  - **Unicode column width (built into `std`):** `std.text.str_width(s: str) -> u64`, `std.text.char_width(c: std.text.Char) -> u64`, `std.text.grapheme_width(g: str) -> u64`. Essential for aligning tree bars and filenames with CJK/emoji characters.
  - **ANSI sequence stripping:** official `ansi` package (`ansi.strip_into`, pure) if needed, though emitting ANSI SGR codes directly (`\x1b[...m`) via `std.bytes.Bytes` is trivial and zero-dep.
  - **LS_COLORS parsing:** Not in `std` or official packages. Must be implemented in Blood (small pure module parsing `$LS_COLORS` extensions and file-type codes, matching `dust`/`lscolors` behavior).

### Data Structures and Algorithms

- **Hash maps and sets (prelude):**
  - `Map<K, V>` and `Set<T>` (`K`/`T: Eq + Hash`). For inode deduplication, key on a `@derive(Copy, Eq, Hash)` struct `InodeKey { dev: u64, ino: u64 }`.
  - Use `get_view` / `get_cloned` / `contains` / `insert` to avoid unnecessary clones.
- **Sorting:**
  - `Vec.sort()`, `Vec.sort_by((T, T) -> Ordering)`, and `std.sort.sort_by_key(mut xs, key)`.
- **Strings and UTF-8:**
  - `str` (24-byte value, inline <=23B, guaranteed valid UTF-8), `std.bytes.Bytes` (mutable byte buffer builder for fast output formatting without repeated string allocations), `std.text` (`join`, `show`, `push_u64`, `push_i64`, `from_utf8`, `from_utf8_slice`, `ascii_lower_str`, `eq_ignore_ascii_case`, `chars`, `str_width`).
  - Note: `s[a..b]` traps if `a` or `b` is not a UTF-8 char boundary; use `s.is_char_boundary` / `s.floor_char_boundary` or iterate `s.chars()`.
- **Regex and glob matching:**
  - **Regex:** official `regex` package (`Dep { name: "regex", source: .Blood }`, pure). Supports `regex.Matcher.compile(pattern, CompileOptions {})`, `regex.is_match(m, s)`, `regex.is_match_bytes(m, b)`, DFA + Teddy + Aho-Corasick + PikeVM backends.
  - **Glob / ignore files:** official `walk` package provides `walk.Glob` and `walk.Ignore` (`.gitignore` semantics).
- **JSON serialization (`std.json`):**
  - `@derive(std.Json)` on structs/enums, `std.json.encode(x) -> str`, `std.json.encode_pretty(x) -> str`, `std.json.encode_pretty_into(x, opts, mut out)`. Directly supports `dust -j` / `--output-json`.
- **TOML / config parsing:**
  - Official `toml` package (`Dep { name: "toml", source: .Blood }`, pure): `toml.parse(text) -> toml.Value`, `toml.parse_bytes(bytes)`, with typed accessors `get_bool`, `get_int`, `get_str`, `get_array`, `get_table`. Directly supports `dust`'s `~/.config/dust/config.toml` / `~/.dust.toml` config file.
- **Time and date (`std.time`):**
  - `std.time.Timestamp`, `std.time.DateTime`, `std.time.local(ts)`, `std.time.utc(ts)`, `std.time.format_civil(dt, fmt)`, `std.time.parse_date(s)`, `std.time.wall_ns()`. Directly supports `dust`'s file-time filtering (`-t` / `--filetime`, `--files-from`, etc.).

### Concurrency and Threading

- **Built into `std.tasks` and `std.sync`:**
  - `provide { std.tasks.PoolTasks }` provides OS-thread parallelism (`std.tasks.Tasks.width()`, `std.os.cpu_count()`).
  - Scoped tasks: `scope { fork { ... } }`, `scope(max_concurrency = N) { ... }`, `std.tasks.for_n_bounded` / `for_n_unordered` (up to 64 workers).
  - Parallel CPU helpers: `par_map`, `par_for`, `par_map_dynamic`, `par_for_chunks_mut`.
  - Synchronization: `std.sync.Channel<T>` (linear MPMC FIFO, `Sink<T>`), `std.sync.Mutex<T>` (inline linear zero-heap lock), `std.sync.Atomic<T>`, `std.sync.Shared<T>` (linear atomic-RC).
  - **Key rule:** `std.os.Libc` is a `shareable extern service`, so scoped worker threads under `PoolTasks` can call `DirFd`, `DirCursor`, `fstatat`, and `statx` directly in parallel without needing custom C threading.

### FFI / C Interop Needs

- **Custom C FFI needed: NONE.**
- Every required POSIX syscall (`openat`, `getdents64`, `fstatat`, `statx`, `lstat`, `stat`, `readlinkat`, `ioctl(TIOCGWINSZ)`, `isatty`, `sysconf(_SC_NPROCESSORS_ONLN)`) is already bound in `std.os.Libc`, `std.os.DirFd`, `std.os.DirCursor`, and `std.sys.Tty`.
- Only `ffi: Ffi {}` in `package.blood` is required to permit `provide { std.os.Libc }`.
- One potential optional POSIX gap: `getmntent` / `/proc/mounts` or `statfs`/`statvfs` for `--skip-total` / filesystem type filtering (e.g. skipping pseudo-filesystems on Linux). On Linux, `/proc/mounts` is a plain text file readable via `std.sys.Fs.read_text("/proc/mounts")`, and `std.os.DirFd.is_linux_kernfs(dir)` / `linux_fs_magic(dir)` are already in `std.os.DirFd`, so no C FFI is needed there either.

### Unit Test Runner Conventions

- Place tests in sibling `*_tests.blood` files (e.g., `tree.blood` -> `tree_tests.blood`); `*_spec.blood`, `tests.blood`, and inline `test` blocks also work.
- Tests are written as `test "description" { ... }` using `assert` or `std.test.assert_eq(label, got, want)`.
- Tests in `*_tests.blood` may `provide { std.sys.Host, std.os.Libc, std.tasks.PoolTasks }` and use `?` propagation.
- Test isolation helpers in `std`:
  - `std.r#test.TempDir.with_prefix("dustblood-")` (linear; close with `TempDir.close(move t)`) for real filesystem tests (symlinks, hardlinks, blocks, permissions).
  - `provide { std.sys.MemFs }`, `std.sys.Env.Test`, `std.sys.Stdio.Capture`, `std.sys.Clock.Fixed` for deterministic unit tests without touching disk.
- Run with `blood test` (exits `2` if 0 tests match a filter).

---

## 3. Gaps Requiring Custom Blood Code

1. **`LS_COLORS` parser and matcher:** Parse `$LS_COLORS` into extension/file-type ANSI SGR codes with sensible defaults when unset.
2. **Human-readable byte formatting:** SI (`B`, `K`, `M`, `G`, `T`) vs binary (`B`, `KiB`, `MiB`, `GiB`, `TiB`) and fixed-unit (`-o`) formatters matching `dust`'s rounding and width rules.
3. **Tree / bar renderer:** Box-drawing tree connectors (`┌─┴`, `├─┴`, `└─┴`, etc.), proportional shaded bar (`█▓▒░`), depth/width truncation respecting `std.text.str_width`, reverse mode (`-r`), and stacked bars.
4. **`dust` config file loader:** Locate `~/.config/dust/config.toml` / `~/.dust.toml` (and `$XDG_CONFIG_HOME`) via `std.sys.Env.var` and parse with the official `toml` package, merging defaults under CLI overrides.
5. **Parallel `du` walker with inode dedup:** Build on `std.os.DirFd` + `std.os.DirCursor` + `fstatat`/`statx` + `PoolTasks` + `Channel<DirJob>` (or `walk.StealWorker`) with a `Set<InodeKey>` (for hardlink dedup when `nlink > 1`), `-x` same-filesystem check (`st_dev`), `-L` follow-symlinks cycle detection, and `-X`/`-e`/`-v` filter hooks.

---

## 4. Recommended Project Skeleton for `dustblood/`

```text
dustblood/
├── package.blood          # name: "dustblood", entry: "dustblood.main", ffi: Ffi {}, deps: regex, toml, walk
├── main.blood             # Entry point (provides Host, Libc, PoolTasks; wires CLI -> config -> walk -> filter -> display)
├── cli.blood              # @derive(cli.Command) (or cli.Spec) flag definitions and validation
├── cli_tests.blood
├── config.blood           # TOML config discovery and CLI merge
├── config_tests.blood
├── node.blood             # Node / Tree data structures, InodeKey, size aggregation, sorting
├── node_tests.blood
├── walk.blood             # Parallel DirFd + DirCursor + fstatat/statx walker, hardlink dedup, -x, -L, filters
├── walk_tests.blood       # TempDir tests for real files, hardlinks, symlinks, permissions, errors
├── filter.blood           # Depth, min-size, regex (-e/-v), file-type, filetime, top-N pruning
├── filter_tests.blood
├── display.blood          # Tree layout, bar chart, human-readable sizes, JSON output (-j)
├── display_tests.blood
├── color.blood            # LS_COLORS parser, ColorMode integration, ANSI SGR formatting
└── color_tests.blood
```

### Important Blood Language Constraints to Keep in Mind

- **No imports:** Only `@prelude` items (`Vec`, `Box`, `Option`, `Map`, `Set`, `Ordering`, `NotFound`) are unqualified; qualify `std.*`, `cli.*`, `regex.*`, `toml.*`, `walk.*`.
- **No `dyn` / trait objects:** Model polymorphism with `enum`s or `<T: Trait>`.
- **Zero-RC ownership:** Tree structures should use either an index arena (`Vec<Node>` with `u32` child indices, ideal for `dust`'s tree aggregation and pruning) or `Box<Node>` rather than recursive enums matched by value.
- **Checked arithmetic:** `+`, `-`, `*` trap on overflow; use `u64` for byte/block totals and saturate or clamp signed `i64` stat fields (`std.num.max(0i64, st_blocks).to_u64() * 512u64`).
- **No inline `/* */` comments:** Use `//` and `///` only.
