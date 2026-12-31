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
