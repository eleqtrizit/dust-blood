# DustBlood Architecture (`ARCH.md`)

`dustblood` is a Blood (`v0.0.29`) rewrite of `dust` (`du-dust` v1.2.8), exposed to users as the `dustb` CLI.
All source files live under `src/` in `namespace dustblood` with sibling `*_tests.blood` unit test files.

## Entry Points and Commands

- **Binary entry:** `dustblood.main` (`src/main.blood`), installed globally as `dustb` (`~/.local/bin/dustb`)
- **Release installer (`install.sh`):** POSIX `sh` `curl`-pipe installer that resolves the latest (or `--version`) GitHub Release for `macos-arm64`, `linux-x86_64`, or `linux-arm64`, verifies its `.sha256` checksum, and atomically installs `dustb` to `~/.local/bin/dustb` (or `--dir`/`DUSTB_INSTALL_DIR`)
- **Task runner (`Justfile`):**
  - `just build`: builds optimized `target/dustblood` (`blood build --release dustblood.main -o target/dustblood`)
  - `just test`: runs unit tests (`blood test`)
  - `just lint`: runs typecheck and lint (`blood check` and `blood lint`)
  - `just oracle`: runs the differential oracle (`python3 tests/diff_oracle.py --phase all --candidate target/dustblood`)
  - `just install`: builds and installs the binary to `~/.local/bin/dustb` (`mkdir -p "$HOME/.local/bin" && install -m755 target/dustblood "$HOME/.local/bin/dustb"`)
  - `just binary [tag]`: builds, packages (`target/dist/dustb-<tag>-<os>-<arch>.tar.gz` + `.sha256`), and uploads the current OS/arch binary to GitHub Releases via `gh` (defaults `tag` to `v<version>` from `package.blood`)
- **Direct Blood commands:**
  - `blood test --release` or `blood test -k <filter>`
  - `blood build --dev dustblood.main -o target/dustblood`
  - `blood run dustblood.main -- [ARGS...]`

## Module Layout and Acyclic Dependency DAG

```text
Layer 0 (pure leaves, zero internal deps):
  src/types.blood      Shared structs, enums, error types, ordering helpers
  src/format.blood     Pure number/unit/time/width/name formatting

Layer 1 (depends on Layer 0):
  src/cli.blood        CLI argument parsing, flag validation, help/version text
  src/platform.blood   OS/POSIX boundary (std.os.Libc: CStat/statx, TIOCGWINSZ, isatty, local time)

Layer 2 (depends on Layers 0..1):
  src/config.blood     TOML config discovery/parsing (official `toml` pkg) + CLI merge
  src/aggregate.blood  Pure top-N max-heap selection (get_biggest) + file-type grouping (-t)
  src/display.blood    Pure tree/bar/screen-reader/LS_COLORS/JSON string rendering
  src/progress.blood   Lock-free atomic progress state and live stderr spinner reporter (-P)

Layer 3 (depends on Layers 0..2):
  src/walker.blood     Path simplification, parallel DirFd/DirCursor/fstatat_in directory walk (-T), filtering, inode dedup

Layer 4 (entry):
  src/main.blood       Provides Host, Libc, PoolTasks; wires cli -> config -> progress + walker -> aggregate -> display
```

## Data Flow

1. `main` calls `cli.parse_args(std.os.args())` to get `CliAction` (`Help`, `Version`, or `Run { options }`).
2. `config.load_and_resolve(cli_opts, local_midnight_epoch)` discovers/parses TOML config and merges CLI overrides into `ResolvedConfig`.
3. `walker.simplify_dir_names` normalizes and deduplicates root paths; `main` spawns `progress.run_progress_loop` concurrently with `walker.walk_with_progress` (parallel `std.tasks.for_n_unordered` + `std.sync.Channel` + `DirFd`/`DirCursor`/`fstatat_in` for `-T > 1`, sequential for `-T 1`), applies walk-time filters, and runs deterministic `clean_inodes` hardlink deduplication.
4. `aggregate.get_biggest` (or `aggregate.get_all_file_types` for `-t`) prunes the `Node` tree into a `DisplayNode` tree while progress displays `Preparing:`, then `progress.progress_finish` clears the stderr line before printing errors or results.
5. `display.render_tree` (or `display.render_json` for `-j`) formats output to `str`, and `main` writes it to stdout via `std.sys.Stdio.write_out_no_sigpipe` (exiting 0 on `BrokenPipe`).

## Phased Rollout

- **Phase 1 (MVP core parity):** Core CLI flags, POSIX stat (`st_blocks * 512` with NTFS cap), iterative walk, hardlink dedup, `-d`/`-n`/`-D`/`-F`/`-z`/`--collapse`, tree/bar/reverse/screen-reader/JSON rendering, exit codes 0/1/2.
- **Phase 2 (Extended parity):** TOML config file loading, regex filtering (`-e`/`-v`/`-I`), time filtering (`-M`/`-A`/`-y`/`-m`), file-type grouping (`-t`), `--files-from`/`--files0-from`, `LS_COLORS`.
- **Phase 3 (Concurrency & extras):** Parallel walking (`-T` with `std.tasks.PoolTasks` + `DirFd`/`DirCursor`/`fstatat_in`), live stderr progress spinner (`-P`), `-S` deprecation warning. Remaining optional extras: Ctrl-C handler, Linux `--shared-blocks` (FIEMAP).
