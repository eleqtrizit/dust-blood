# Test plan for dustblood

This document defines the test inventory, fixture strategy, unit test contracts, and differential oracle harness for rewriting `dust` (Rust, v1.2.8) in Blood at `/home/agustin/repos/dust-blood/dustblood`.

## Reference oracle build and baseline status

Verified on this machine (Linux, `rustc 1.97.1`, `cargo 1.97.1`, `blood 0.0.28`):

- Command: `cd /home/agustin/repos/dust-blood/dust && cargo test --no-fail-fast`
- Build time: 5.88s (`dev` / `test` profile).
- Reference binary: `/home/agustin/repos/dust-blood/dust/target/debug/dust` (`Dust 1.2.8`). For faster batch runs in the differential harness, build the release binary with `cargo build --release` (`/home/agustin/repos/dust-blood/dust/target/release/dust`).
- Baseline test results on Linux:
  - Unit tests (`src/main.rs`): 40 passed, 0 failed, 0 ignored.
  - `tests/tests.rs`: 0 tests (empty file).
  - `tests/test_exact_output.rs`: 8 passed, 0 failed, 0 ignored.
  - `tests/test_flags.rs`: 39 passed, 0 failed, 1 ignored (`test_shared_blocks_counts_reflinks_once`, requires `DUST_REFLINK_DIR` on a btrfs or XFS mount).
  - `tests/tests_symlinks.rs`: 5 passed, 0 failed, 0 ignored.
  - Active Linux total: 93 tests (92 passed, 1 ignored).
  - Source total across all platforms and features: 96 tests (41 unit, 55 integration; 3 tests are macOS-only or `not(shared_extents)`).

## Inventory of existing tests in `dust/`

All 96 tests in `dust/` grouped by feature area.

### 1. Path normalization and parent detection (8 unit tests)

Source: `dust/src/utils.rs`

| Test | What it verifies |
|---|---|
| `test_simplify_dir` | Single relative path `"a"` stays `"a"`. |
| `test_simplify_dir_rm_subdir` | Subdirectories (`a/b/c`, `a/b/d/f`) are collapsed into ancestor `a/b`, order-independent. |
| `test_simplify_dir_duplicates` | Trailing slashes and `.` segments (`a/b//`, `a/././b///`, `c/.`, `c/././.`) deduplicate cleanly. |
| `test_simplify_dir_rm_subdir_and_not_substrings` | Unrelated paths sharing a component (`a/b`, `c/a/b/`, `b`) are all kept. |
| `test_simplify_dir_dots` | `"src/."` simplifies to `"src"`. |
| `test_simplify_dir_substring_names` | Prefix-similar names (`src/`, `src_v2`) are not falsely collapsed. |
| `test_is_a_parent_of` | Strict ancestor checks (`/usr` vs `/usr/andy`, `/usr/.`, `/usr/`, `/usr`, siblings, prefix substrings). |
| `test_is_a_parent_of_root` | Root `/` is parent of `/usr` and `/usr/andy`, not parent of `/`. |

### 2. Config, CLI precedence, and size parsing (8 unit tests)

Source: `dust/src/config.rs`

| Test | What it verifies |
|---|---|
| `config_locations_use_xdg_config_home` | Respects `XDG_CONFIG_HOME` when set; falls back to `~/.config/dust/config.toml` plus `~/.dust.toml`. |
| `test_get_current_date_epoch_seconds` | Returns local midnight (00:00:00) for today's date in Unix epoch seconds. |
| `test_conversion` | `convert_min_size` parses raw bytes, binary suffixes (`Ki`, `MiB`, `M`, `Gi`), decimal suffixes (`Mb`), rejects invalid strings (`95RUBBISH`, `1.5M`, `1 M`, `-5`), rejects overflow (`99999999T`, `2^64`), and accepts `usize::MAX`. |
| `test_min_size_from_config_applied_or_overridden` | CLI `--min-size` overrides config `min-size`; parses `KiB`, `kb`, `KB`. |
| `test_get_depth` | Default `usize::MAX`, CLI `--depth` overrides config `depth`. |
| `test_get_filetime` | Parses `-m`/`--filetime` values `a`/`accessed`, `m`/`modified`, `c`/`changed`, and `None`. |
| `test_get_number_of_lines` | Default `None`, CLI `--number-of-lines` overrides config. |
| `test_get_number_of_lines_with_output_json` | `--output-json` leaves `get_number_of_lines` as `None` (caller defaults to `usize::MAX`), unless explicit CLI or config value is provided. |

### 3. Directory walking, inode deduplication, and shared blocks (10 unit tests, 3 integration tests)

Source: `dust/src/dir_walker.rs` (unit), `dust/tests/test_flags.rs` (integration)

| Test | Kind | Gate | What it verifies |
|---|---|---|---|
| `test_should_ignore_file` | Unit | All | `clean_inodes` keeps first `(inode, dev)` and drops duplicates when using disk blocks. |
| `test_should_not_ignore_files_if_using_apparent_size` | Unit | All | `clean_inodes` keeps duplicate inodes when `use_apparent_size` is true. |
| `test_full_clones_counted_once` | Unit | `not(shared_extents)` | Non-Linux clone ID mode counts full clones once (second clone size becomes 0). |
| `test_count_range` | Unit | `shared_extents` (Linux) | Interval union (`count_range`) merges overlapping/split/disjoint physical byte ranges accurately. |
| `test_shared_extents_counted_once` | Unit | `shared_extents` (Linux) | Full clone contributes 0; partial clone contributes only rewritten extents. |
| `test_total_ordering_of_sort_by_inode` | Unit | All | `sort_by_inode` defines a strict total order across `Some((ino, dev))` and `None`. |
| `test_walk_deeply_nested_tree` | Unit | Ignore on macOS | Iterative walker handles depth 500 without stack overflow (`count_nodes == 501`, `max_depth == 500`). |
| `test_walk_wide_directory` | Unit | All | Parallel walker handles 500 sibling files in one directory without lost entries. |
| `test_walk_missing_root_records_file_not_found` | Unit | All | Missing root path is recorded in `errors.file_not_found`. |
| `test_walk_permission_denied_subdir_is_recorded` | Unit | `unix` | `chmod 000` subdirectory is recorded in `errors.no_permissions` (skips cleanly if running as root). |
| `test_shared_blocks_counts_clones_once` | Integration | `macos` | APFS `cp -c` clone counted once under `--shared-blocks`. |
| `test_shared_blocks_cloned_sparse_file` | Integration | `macos` + `exact-shared-blocks` | Sparse APFS clone with hole offset does not overflow. |
| `test_shared_blocks_counts_reflinks_once` | Integration | `linux` + `#[ignore]` | Reflinked full and partial clones on btrfs/XFS under `--shared-blocks`. |

### 4. Symlinks and hardlinks (5 integration tests)

Source: `dust/tests/tests_symlinks.rs` (all ignored on Windows)

| Test | What it verifies |
|---|---|
| `test_soft_sym_link` | Soft symlink inside walked dir appears alongside target under `-s`. |
| `test_hard_sym_link` | Hard link to same inode in one dir is deduplicated (only one path appears). |
| `test_hard_sym_link_no_dup_multi_arg` | Hard link across two root CLI args appears once, not twice. |
| `test_root_symlink_to_dir_no_follow` | Passing a symlink-to-dir as a root CLI arg traverses into it even without `-L`. |
| `test_recursive_sym_link` | Self-referential directory symlink terminates without infinite loop and renders the link entry. |

### 5. Exact tree layout, Unicode width, apparent size, and permissions (8 integration tests)

Source: `dust/tests/test_exact_output.rs` (all ignored on Windows)

| Test | What it verifies |
|---|---|
| `test_main_basic` | Exact tree, bar, and percentage output for `test_dir` with `-c -B`. |
| `test_main_multi_arg` | Duplicate and nested root args (`many/`, `test_dir`, `test_dir`) deduplicate to the same output as single root. |
| `test_main_long_paths` | `-p` prints full paths and adjusts bar width accordingly. |
| `test_substring_of_names_and_long_names` | Names that are substrings (`dir`, `dir_substring`, `dir_name_clash`) do not collide; >80-char name truncates with `..`. |
| `test_unicode_directories` | Wide CJK (`ラウトは難しいです！.japan`) and emoji (`👩.unicode`) filenames align columns by terminal display width. |
| `test_apparent_size` | `-s -b` shows exact byte counts (`0B` for `a_file`, `6B` for `hello_file`). |
| `test_permission_normal` | Unreadable directory prints summary stderr message suggesting `--print-errors`. |
| `test_permission_flag` | `--print-errors` prints the specific unreadable directory path to stderr. |

### 6. Display formatting, bars, units, timestamps, and JSON (14 unit tests, 13 integration tests)

Source: `dust/src/display.rs`, `dust/src/display_node.rs` (unit), `dust/tests/test_flags.rs` (integration)

| Test | Kind | What it verifies |
|---|---|---|
| `test_format_str` | Unit | Basic line formatting (`4.0Ki ┌─┴ short`). |
| `test_format_str_long_name` | Unit | ASCII name truncation to `..` based on `longest_string_length`. |
| `test_format_str_long_name_wide_chars` | Unit | Wide-char truncation by display column width (26 total cols, not char count). |
| `test_format_str_screen_reader` | Unit | Screen-reader format: `<name> <depth> <size> <percent>`. |
| `test_machine_readable_filecount` | Unit | `"count"` format prints raw integer without unit suffix. |
| `test_human_readable_number` | Unit | Binary units (`B`, `Ki`, `Mi`, `Gi`, `Ti`, `Pi`) and decimal precision rules. |
| `test_human_readable_number_si` | Unit | SI base-1000 units (`K`) and rounding boundary (`9.95Ki` to `10Ki`, `9999` to `10K`). |
| `test_human_readable_number_kb` | Unit | Forced unit formats (`b`, `bytes`, `kb`, `k`, `kib`, `mib`, `gib`). |
| `test_draw_data` | Unit | Depth 1 full bar (`█████████████`). |
| `test_draw_data2` | Unit | Depth 2 partial bar (`███████░░░░░░`). |
| `test_draw_data3` | Unit | Depth 3 bar shading (`▒`) and `bars_on_right` mirroring. |
| `test_draw_data4` | Unit | Depth 4 and 5+ clamp to the same shading glyph (`▓`). |
| `test_get_pretty_file_modified_time` | Unit | Formats Unix timestamps as local `YYYY-MM-DDTHH:MM:SS` (epoch, past, future). |
| `test_serialize_non_utf8_name` | Unit (`unix`) | `DisplayNode` JSON serialization replaces invalid UTF-8 bytes (`0xff`) with `U+FFFD`. |
| `test_basic_output` | Integration | Default tree connectors (`┌─┴`, `├──`, `┌──`) and filenames appear. |
| `test_output_no_bars_means_no_excess_spaces` | Integration | `-b` omits trailing space padding after names. |
| `test_reverse_flag` | Integration | `-r` flips tree connectors (`└─┬`, `└──`) and order. |
| `test_output_skip_total` | Integration | `--skip-total` omits `(total)` root for multiple args. |
| `test_output_screen_reader` | Integration | `--screen-reader` prints `<name> <depth>` with no box-drawing or block glyphs. |
| `test_no_color` | Integration | `-c` strips ANSI escape sequences (`\x1B[31m`, `\x1B[0m`). |
| `test_force_color` | Integration | `-C` emits ANSI color escape sequences even without a TTY. |
| `test_number_of_files` | Integration | `-f` counts files per node (`1` per file, `2` for `many` and `test_dir`). |
| `test_filetime_output_uses_unix_timestamp` | Integration | `--filetime modified` succeeds on newly created file. |
| `test_mtime_filter_uses_unix_timestamp` | Integration | `--mtime 0` matches a file modified yesterday. |
| `test_json_output_with_filetime` | Integration (`unix`) | `-j -m m` renders `size` as formatted timestamp string, not raw integer. |
| `test_json_output_with_non_utf8_file_name` | Integration (`unix`) | `-j` produces valid JSON with `U+FFFD` replacement for non-UTF-8 filename. |
| `test_threads_flag_works` | Integration | `-T 1` succeeds and traverses normally. |

### 7. Filtering, depth, grouping by type, collapse, input lists, and errors (1 unit test, 24 integration tests)

Source: `dust/src/filter_type.rs` (unit), `dust/tests/test_flags.rs` (integration)

| Test | Kind | What it verifies |
|---|---|---|
| `test_others_node_is_sorted_by_size` | Unit | `get_all_file_types` aggregates tail extensions into `(others)` and sorts `(others)` by total size. |
| `test_d_flag_works` | Integration | `-d 1` hides grandchildren (`hello_file`). |
| `test_d0_works_on_multiple` | Integration | `-d 0` with two roots displays both top-level names. |
| `test_d_flag_works_and_still_recurses_down` | Integration | `-d 1 -f` still aggregates counts from deeper descendants (`4` for `test_dir2`, `1` for `dir`). |
| `test_ignore_dir` | Integration | `-X dir_substring` excludes matching directory without excluding `dir`. |
| `test_ignore_all_in_file` | Integration | `-I <file>` reads regex patterns line-by-line and excludes `.secret`. |
| `test_ignore_all_in_file_rejects_invalid_regex` | Integration | Invalid regex in `-I` file exits with code 1 and logs `"Ignoring bad value for regex"`. |
| `test_hidden_flag` | Integration | Default shows `.hidden_file`; `-i` hides hidden entries. |
| `test_show_files_by_type` | Integration | `-t` groups files by extension (`.unicode`, `.japan`, `.rs`, `(no extension)`) under `(total)`. |
| `test_show_files_by_type_with_filetime` | Integration (`unix`) | `-t -m m` takes max (newest) timestamp per extension, not sum of timestamps. |
| `test_show_files_only` | Integration (`unix`) | `-F` shows only files, omitting directory nodes (`many`). |
| `test_show_files_by_regex_match_lots` | Integration | `-e \.rs$` matches Rust files and sums non-zero size. |
| `test_show_files_by_regex_match_nothing` | Integration | `-e match_nothing$` yields `0B ┌── tests`. |
| `test_show_files_by_regex_match_multiple` | Integration | Multiple `-e` flags OR-match across patterns. |
| `test_show_files_by_invert_regex` | Integration | `-v` excludes matching filenames (verified via `-f` counts: 0, 2, 4). |
| `test_show_files_by_invert_regex_match_multiple` | Integration | Multiple `-v` flags exclude all listed patterns. |
| `test_collapse` | Integration | `--collapse many` keeps `many` in output while hiding its children. |
| `test_handle_duplicate_names` | Integration | Two args named `dup_name` disambiguate using parent directory (`andy`, `dave`). |
| `test_handle_duplicate_names_only_dir` | Integration | `-D` works with disambiguated duplicate root names without re-statting fake names on disk. |
| `test_files_from_flag_file` | Integration | `--files-from <file>` reads newline-delimited target paths. |
| `test_files0_from_flag_file` | Integration | `--files0-from <file>` reads NUL-delimited target paths. |
| `test_files_from_overrides_configured_files0_from` | Integration | CLI `--files-from` overrides `files0-from` set in TOML config. |
| `test_files_from_flag_stdin` | Integration | `--files-from -` reads newline-delimited paths from stdin. |
| `test_files_from_ignores_empty_lines` | Integration | Empty lines in `--files-from -` are skipped cleanly. |
| `test_files0_from_flag_stdin` | Integration | `--files0-from -` reads NUL-delimited paths from stdin. |
| `test_cli_paths_ignore_empty_arguments` | Integration | Empty string `""` CLI path argument is ignored. |
| `test_with_bad_param` | Integration | Nonexistent path exits nonzero and writes `"No such file or directory"` to stderr. |

## Test fixtures and deterministic replication

### Static fixtures in `dust/tests/`

Six static fixture trees exist in `dust/tests/`:

1. `dust/tests/test_dir/`
   - `many/a_file` (0 bytes)
   - `many/hello_file` (6 bytes)
2. `dust/tests/test_dir2/`
   - `dir/hello` (5 bytes)
   - `dir_name_clash` (5 bytes)
   - `dir_substring/hello` (6 bytes)
   - `long_dir_name_what_a_very_long_dir_name_what_happens_when_this_goes_over_80_characters_i_wonder` (0 bytes)
3. `dust/tests/test_dir_files_from/`
   - `a_file` (0 bytes)
   - `hello_file` (6 bytes)
   - `files_from.txt` (70 bytes: `tests/test_dir_files_from/a_file\ntests/test_dir_files_from/hello_file\n`)
   - `files0_from.txt` (70 bytes: NUL-separated version of the same two paths)
4. `dust/tests/test_dir_hidden_entries/`
   - `.hidden_file` (18 bytes: `something\n.secret`)
   - `.secret` (0 bytes)
5. `dust/tests/test_dir_matching/`
   - `andy/dup_name/hello` (0 bytes)
   - `dave/dup_name/hello` (0 bytes)
6. `dust/tests/test_dir_unicode/`
   - `ラウトは難しいです！.japan` (0 bytes)
   - `👩.unicode` (0 bytes)

### Dynamic fixtures created at test runtime

Tests also synthesize temporary trees for scenarios that git or static directories cannot represent reliably:

- Soft symlinks, hard links (single-dir and cross-dir), root symlink-to-dir, and self-referential symlink loops.
- Unreadable directory (`chmod 000`) for permission error reporting. Note: `dust/tests/test_exact_output.rs` writes to fixed global paths in `/tmp/test_dir*` and `/tmp/unreadable_dir`, which is unsafe for parallel runs. `dustblood` must never use hardcoded `/tmp` paths.
- Non-UTF-8 filename (`bad\xffname`) on Unix.
- Controlled `mtime` files (epoch timestamps like `1593604800`, `1625140800`, `1656676800`, and yesterday at noon).
- Deeply nested tree (500 levels) and wide directory (500 files).
- Temporary TOML config files (`dust.toml`) and invalid regex ignore files.

### Replication strategy for `dustblood`

- **Unit tests in Blood**: Use pure in-memory data structures (`Node`, `DisplayNode`, `Config`) where possible, and `std.r#test.TempDir.with_prefix("dustblood-")` (or `provide { std.sys.MemFs }` for pure fs-logic tests) for filesystem walker tests. Always restore `0o755` permissions before `TempDir.close` so cleanup never fails.
- **Differential harness**: Build a deterministic fixture generator script (creates a fresh `mktemp -d` tree with known file sizes, extensions, hidden files, duplicate dir names, long names, Unicode names, symlinks, hardlinks, fixed `mtime`s via `touch -d`, and a `000` subdir) AND also run read-only comparisons against `dust/tests/test_dir*` directly (without copying to `/tmp/`). Because both `dust` and `dustblood` run against the exact same directory on the same filesystem in the same invocation, block sizes and inodes match identically.

## Concrete Blood unit test contracts per module

Tests live in sibling `*_tests.blood` files (or inline `test` blocks per Blood convention) and run via `blood test`. Each module below lists the required test cases, covering all 41 existing `dust` unit tests plus gaps in `dust` (`filter`, `node`, `cli`).

### Module: `utils` (path simplification and hierarchy)

- `test_simplify_dir_single`: single path unchanged.
- `test_simplify_dir_collapses_subdirs`: `["a/b/c", "a/b", "a/b/d/f"]` and reversed order both yield `{"a/b"}`.
- `test_simplify_dir_dedup_slashes_and_dots`: trailing `/`, `//`, `/.`, `/././.` normalize and deduplicate.
- `test_simplify_dir_preserves_substrings`: `["src/", "src_v2"]` yields both; `["a/b", "c/a/b/", "b"]` yields all three.
- `test_is_a_parent_of`: positive ancestor cases, negative equal/self/trailing-slash/dot/sibling/prefix-substring cases, and `/` root edge cases.

### Module: `config` and `cli` (parsing, config merge, size units)

- `test_config_locations_xdg`: `XDG_CONFIG_HOME` set vs unset returns expected search order (`~/.dust.toml` + XDG or `~/.config/dust/config.toml`).
- `test_parse_min_size_valid`: raw integer, `Ki`, `MiB`, `M`, `Mb`, `Gi`, `kb`, `KB`, `u64.MAX`.
- `test_parse_min_size_invalid_and_overflow`: `"95RUBBISH"`, `"1.5M"`, `"1 M"`, `"-5"`, `"99999999T"`, `"18446744073709551616"` return error / `.None` without trapping.
- `test_cli_overrides_config`: `depth`, `min_size`, `number_of_lines`, `filetime`, and `files_from` vs `files0_from` precedence.
- `test_json_output_line_limit`: `--output-json` without explicit `-n` leaves line limit unbounded (`u64.MAX`), while explicit `-n` or config `number_of_lines` still applies.
- `test_filetime_parsing`: `a`/`accessed`, `m`/`modified`, `c`/`changed`, invalid value rejected.
- `test_mtime_filter_parsing`: `+N`, `-N`, `N`, `=N` operators and day-to-epoch conversion relative to midnight.

### Module: `dir_walker` (traversal, inode dedup, shared extents, error capture)

- `test_clean_inodes_dedups_disk_blocks`: duplicate `(ino, dev)` returns `.None` when `use_apparent_size == false`.
- `test_clean_inodes_keeps_dups_apparent_size`: duplicate `(ino, dev)` returns `.Some(node)` when `use_apparent_size == true`.
- `test_sort_by_inode_total_order`: transitivity and antisymmetry across `Some((ino, dev))` and `None`.
- `test_count_range_intervals`: exact mirror of `dust`'s `test_count_range` (same, split, partial left/right overlap, disjoint, spanning merge).
- `test_shared_extents_dedup`: original + full clone + partial clone produce `[4*4096, 0, 4096]` and total `5*4096`.
- `test_walk_deep_tree_500`: iterative traversal of 500 nested dirs in `TempDir` returns 501 nodes, max depth 500.
- `test_walk_wide_dir_500`: 500 sibling files in `TempDir` returns 501 nodes, 500 children.
- `test_walk_missing_root`: nonexistent root records path in `file_not_found`.
- `test_walk_permission_denied`: `chmod 000` subdir records path in `no_permissions` (guard against running as root; restore `0o755` before cleanup).

### Module: `filter` (tree pruning, aggregation, depth, collapse)

(Addresses a gap in `dust`, which had zero direct unit tests for `filter.rs`.)

- `test_get_biggest_respects_number_of_lines`: truncates tree to top `N` largest nodes while preserving parent totals.
- `test_get_biggest_respects_depth`: `-d 0` and `-d 1` keep summed sizes from deeper levels while pruning displayed children.
- `test_min_size_filters_small_nodes`: nodes below `min_size` are omitted.
- `test_only_dir_and_only_file`: `-D` drops leaf files; `-F` flattens to files only.
- `test_collapse_hides_children`: collapsed directory retains its total size with empty `children`.
- `test_duplicate_root_disambiguation`: two roots with identical basenames (`andy/dup_name`, `dave/dup_name`) get distinct parent labels and survive `-D`.

### Module: `filter_type` (file extension grouping)

- `test_group_by_extension_and_others_sort`: mirrors `test_others_node_is_sorted_by_size` (4 files, limit 2 yields `[("(others)", 60), (".toml", 40)]`, total `100`).
- `test_group_by_extension_no_ext`: files without `.` map to `(no extension)`.
- `test_group_by_extension_with_filetime_takes_max`: when `by_filetime` is active, group size is `max(timestamps)`, not `sum(timestamps)`.

### Module: `display_node` (JSON output and lossy UTF-8)

- `test_json_roundtrip_structure`: `name`, `size`, `children` fields serialize with exact key names matching `dust -j`.
- `test_json_non_utf8_name_replacement`: raw bytes `b"bad\xffname"` serialize with `U+FFFD` and produce valid JSON.
- `test_json_filetime_formats_as_timestamp`: `-j -m m` writes formatted date string for `size`.

### Module: `display` (formatting, bars, units, Unicode width, screen reader)

- `test_human_readable_binary`: exact match on all 12 assertions from `dust`'s `test_human_readable_number`.
- `test_human_readable_si_and_rounding`: `1024*100` (`100Ki` vs `102K`), `10189` (`10Ki`), `10188` (`9.9Ki`), `9999` (`10K`).
- `test_human_readable_forced_units`: `b`, `bytes`, `kb`, `k`, `kib`, `mib`, `gib`, and `"count"`.
- `test_format_line_basic_and_truncate_ascii`: short name and >64-char ASCII truncation with `..`.
- `test_format_line_truncate_wide_unicode`: CJK truncation respects 2-column display width (`"4.0Ki ┌─┴ ラウトは難しい.."`, width 26).
- `test_format_line_screen_reader`: `"short               3 4.0Ki 100%"` with no box/bar glyphs.
- `test_generate_bar_depths_and_right_align`: depths 1 (`█`), 2 (`░`), 3 (`▒`), 4 and 5+ (`▓`), and `bars_on_right` mirroring.
- `test_pretty_file_modified_time`: epoch, past, and future timestamps format as `YYYY-MM-DDTHH:MM:SS` in local time (test with `TZ=UTC` for determinism).

## End-to-end differential test harness plan

Create a self-contained runner script (e.g. `dustblood/tests/diff_oracle.py` using Python 3 stdlib only, zero external deps) that executes both binaries side-by-side on identical fixtures and asserts exact parity.

### Inputs to the harness

- `DUST_BIN`: defaults to `/home/agustin/repos/dust-blood/dust/target/debug/dust` (or `release/dust` if built).
- `DUSTBLOOD_BIN`: path to compiled `dustblood` binary (e.g. `blood build -o ...`).
- Fixed environment for both processes:
  - `TZ=UTC`
  - `LC_ALL=C.UTF-8`
  - `NO_COLOR` unset unless explicitly testing it
  - `LS_COLORS=""` (or fixed value when testing `-C`)
  - `XDG_CONFIG_HOME=<empty temp dir>` and `HOME=<empty temp dir>` so host `~/.dust.toml` or `~/.config/dust/config.toml` cannot pollute runs.

### Standard flags passed to both binaries

Always pass `-P` (disable progress bar) and explicit `-w <width>` (e.g. `-w 80` or `-w 120`) unless specifically testing default non-TTY width behavior. Pass `-c` (no color) for structural tests, and separate cases with `-C` for color parity.

### Differential test matrix

Run every case below against both `dust` and `dustblood`, comparing exit code, stdout, and stderr:

1. **Core tree & layout (MVP)**:
   - Default (`-P -c -w 80 <fixture>`)
   - Reverse (`-r`), no bars (`-b`), bars on right (`-B`), full paths (`-p`), screen reader (`--screen-reader`)
   - Depth limits (`-d 0`, `-d 1`, `-d 2`) and line limits (`-n 3`, `-n 100`)
   - Multi-arg deduplication (`many/`, `test_dir`, `test_dir`) and `--skip-total`
   - Duplicate root names (`andy/dup_name`, `dave/dup_name`) with and without `-D`
   - Unicode and >80-char filenames (`test_dir_unicode`, `test_dir2`)
2. **Size & counting modes (MVP)**:
   - Apparent size (`-s`), file count (`-f`), output formats (`-o si`, `-o b`, `-o k`, `-o kb`, `-o m`, `-o mb`)
   - Min size (`-z 10`, `-z 4KiB`)
3. **Filtering & grouping**:
   - Hidden files default vs `-i`
   - Ignore dir (`-X dir_substring`), ignore file (`-I <file>`), invalid regex in `-I` (exit code 1 + stderr)
   - Regex include (`-e`), multiple `-e`, match nothing; invert regex (`-v`), multiple `-v`
   - Files only (`-F`), dirs only (`-D`), collapse (`--collapse many`)
   - By file type (`-t`), by file type + filetime (`-t -m m`)
4. **Symlinks & hardlinks**:
   - Soft symlink (`-s`), hardlink dedup (single dir and multi-arg), root symlink-to-dir (without `-L`), recursive symlink loop, `-L` dereference
5. **Input lists & config**:
   - `--files-from <file>`, `--files0-from <file>`, `--files-from -` (stdin with blank lines), `--files0-from -` (stdin)
   - `--config <toml>` and CLI override precedence
   - Empty string path arg `""`
6. **JSON & timestamps**:
   - `-j` (parse both outputs with `json.loads` and compare full JSON tree structurally, plus exact string comparison where deterministic)
   - `-j -m m` and `-m m` on fixed-`mtime` fixture under `TZ=UTC`
   - `--mtime 0`, `--mtime +1`, `--mtime -1`
   - `-j` on non-UTF-8 filename (`bad\xffname`)
7. **Errors & colors**:
   - Missing path (exit code + stderr message)
   - Unreadable `000` dir with and without `--print-errors`
   - `-c` (no ANSI), `-C` (ANSI present), `NO_COLOR=1`

### Harness output and exit contract

- Prints one line per case (`PASS` / `FAIL`) plus unified diff of stdout/stderr on failure.
- Supports `--filter <substr>` to run a single group during phased development (e.g. `--filter mvp` before secondary flags are implemented).
- Exits `0` only if all selected cases pass; cleans up temp directories (restoring `0o755` permissions first) in a `finally` block.

## Platform-specific and non-deterministic aspects

| Aspect | Why it varies | Normalization / testing rule |
|---|---|---|
| Filesystem block sizes and directory block overhead | ext4 (4 KiB), tmpfs (0 B dirs), APFS, and 64 KiB block systems report different `st_blocks` for identical file bytes. | Never hardcode disk-block sizes in unit tests. In differential tests, run `dust` and `dustblood` against the same directory on the same mount so both observe identical `st_blocks`. For portable exact-size assertions, use `-s` (apparent size) on files or `-f` (file count). |
| Apparent size of directories | Directory `st_size` depends on filesystem metadata format (e.g. 4096 on ext4 vs entry count on tmpfs/APFS). | Assert exact apparent sizes only on regular files (as `dust`'s `test_apparent_size` does), or compare against the oracle on the same mount. |
| Terminal width and TTY detection | `dust` queries `terminal_size()` and falls back to 80 columns when stdout is not a TTY; it also disables colors when `terminal_size().is_none()`. | Always run differential tests with stdout piped (non-TTY) and pass explicit `-w <N>` (plus one dedicated test omitting `-w` to verify the 80-column fallback). |
| ANSI colors and `LS_COLORS` | Color codes depend on TTY, `NO_COLOR`, and the host's `LS_COLORS` env var. | Pass `-c` for non-color tests. For `-C` tests, pin `LS_COLORS` to a fixed string and unset `NO_COLOR`. |
| Progress indicator | Writes `\r` spinner updates to stderr asynchronously when stderr is a TTY or timer fires. | Always pass `-P` in tests to suppress progress output on stderr. |
| Timestamps and timezones | `get_pretty_file_modified_time` and `--mtime` midnight boundaries use local timezone (`Local`). | Set `TZ=UTC` in both unit tests and the differential harness, and set explicit file mtimes (e.g. midday UTC `1656676800`) on temp fixtures. |
| Permissions (`chmod 000`) | Running as `root` (UID 0) or on filesystems ignoring POSIX mode bits allows reading `000` dirs. | Probe `read_dir` on the `000` dir first; skip the permission-denied assertion if the probe succeeds. Always `chmod 0755` before deleting the temp dir. |
| Tie-breaking in equal-size sibling order | Parallel walking (`rayon` in `dust`) and equal-size nodes can change relative order of equal-size siblings or which hardlink path survives multi-arg dedup. | In fixtures where exact line order is asserted, give sibling files distinct sizes. For multi-arg hardlink dedup (`test_hard_sym_link_no_dup_multi_arg`), assert XOR presence (either path A or path B appears, not both). |
| Non-UTF-8 filenames | Allowed on Linux ext4/tmpfs; rejected by macOS APFS and Windows NTFS. | Gate non-UTF-8 tests to Unix and skip gracefully if `create`/`write` returns an OS error. |
| Shared blocks (`--shared-blocks`) | Requires Linux `FIEMAP` on a reflink-capable FS (btrfs/XFS) or macOS APFS clones (`cp -c`). | Unit-test the pure interval-merging algorithm (`count_range` and extent deduplication) unconditionally; gate live reflink integration tests behind `DUST_REFLINK_DIR` just like `dust`. |
| User config files (`~/.dust.toml`, XDG) | A developer's local `dust` config can change defaults silently. | Override `HOME` and `XDG_CONFIG_HOME` to an empty temp directory in every CLI test. |
