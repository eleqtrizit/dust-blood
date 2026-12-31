# DustBlood specification

Specification and module contracts for `dustblood`, a Blood (`v0.0.29`) rewrite of `dust` (`du-dust` v1.2.8).
Target parity is behavioral equivalence with the Rust implementation in `dust/src/`.

## 1. CLI interface

Binary name: `dustblood` (help/version command name `dustblood`, version from `package.blood`).

### 1.1 Positional arguments

| Argument | Value name | Multiplicity | Default | Description |
|---|---|---|---|---|
| `PATH` | `PATH` | 0..N | `["."]` | Input files or directories. Empty strings are discarded. Ignored when `--files-from` or `--files0-from` is active. |

### 1.2 Options and flags

| Short | Long | Value | Default | Conflicts | Description |
|---|---|---|---|---|---|
| `-d` | `--depth` | `u64` | `u64::MAX` | `-t` | Maximum directory depth to display. Setting `-d` also sets default `-n` to `u64::MAX`. |
| `-T` | `--threads` | `u64` | CPU count | | Number of walker threads. |
| | `--config` | `FILE` | Auto-discover | | Explicit TOML config file path. |
| `-n` | `--number-of-lines` | `u64` | `max(term_h, 30) - 10` (or `u64::MAX` if `-d` or `-j`) | | Number of largest entries to display. |
| `-p` | `--full-paths` | bool | `false` | | Show full paths instead of shortened basenames. |
| `-X` | `--ignore-directory` | `PATH` (repeatable) | none | | Exclude any file or directory matching this path. |
| `-I` | `--ignore-all-in-file` | `FILE` | none | | Read newline-separated regexes from `FILE` and append to `--invert-filter`. |
| `-L` | `--dereference-links` | bool | `false` | | Treat symlinks as directories/targets and follow them. |
| `-x` | `--limit-filesystem` | bool | `false` | | Stay on the same filesystem(s) as the supplied root path(s). |
| `-s` | `--apparent-size` | bool | `false` | | Use file byte length (`st_size`) instead of allocated blocks (`st_blocks * 512`). Also disables hardlink deduplication. |
| | `--shared-blocks` | bool | `false` | | Count blocks shared by copy-on-write clones (Linux reflinks via FIEMAP, macOS APFS clones) only once. Ignored if `-s`, `-f`, or `-m` is set. |
| `-r` | `--reverse` | bool | `false` | | Print tree top-down (root at top, biggest children highest). Default is bottom-up (root at bottom). |
| `-c` | `--no-colors` | bool | `false` | | Disable ANSI colors. |
| `-C` | `--force-colors` | bool | `false` | | Force ANSI colors even when stdout is not a TTY or `NO_COLOR` is set. |
| | `--dim` | bool | `false` | | Render percent bars in dark gray ANSI color. |
| `-b` | `--no-percent-bars` | bool | `false` | | Hide percent bars and percentages. |
| `-B` | `--bars-on-right` | bool | `false` | | Draw percent bars growing right-to-left (anchored on the right). |
| `-z` | `--min-size` | `SIZE` | none | | Exclude output entries with `size <= min_size`. Accepts `<digits>[unit]` (e.g. `40000`, `10M`, `30MB`, `20KiB`). |
| `-R` | `--screen-reader` | bool | `false` | | Screen reader output: removes tree symbols and bars, inserts a depth column. |
| | `--skip-total` | bool | `false` | | Omit the root / `(total)` row. |
| `-f` | `--filecount` | bool | `false` | | Count files instead of disk space (each file = 1, directories = sum of children). |
| `-i` | `--ignore-hidden` | bool | `false` | | Exclude dot-files and dot-directories (entries whose basename starts with `.`). |
| `-v` | `--invert-filter` | `REGEX` (repeatable) | none | `-e`, `-t` | Exclude file paths matching any of these regexes. |
| `-e` | `--filter` | `REGEX` (repeatable) | none | `-v`, `-t` | Include only file paths matching at least one of these regexes. |
| `-t` | `--file-types` | bool | `false` | `-d`, `-D`, `-e`, `-v` | Group output by file extension. |
| `-w` | `--terminal-width` | `u64` | TTY width or `80` | | Override detected terminal width. |
| `-P` | `--no-progress` | bool | `false` | | Disable the stderr progress spinner. |
| | `--print-errors` | bool | `false` | | List every unreadable directory path instead of a single summary message. |
| `-D` | `--only-dir` | bool | `false` | `-F`, `-t` | Display only directories. |
| `-F` | `--only-file` | bool | `false` | `-D` | Display only files (flattened under root). |
| `-o` | `--output-format` | `FORMAT` | IEC auto | | Case-insensitive unit enum: `si`, `b`, `k`/`kib`, `m`/`mib`, `g`/`gib`, `t`/`tib`, `kb`, `mb`, `gb`, `tb`. |
| `-S` | `--stack-size` | `u64` | none | | Deprecated compatibility flag. Print deprecation warning to stderr and ignore value. |
| `-j` | `--output-json` | bool | `false` | | Emit directory tree as JSON on stdout. Sets default `-n` to `u64::MAX`. |
| `-M` | `--mtime` | `[+\|-]N` | none | | Filter files by modification time in days (accepts leading hyphen). |
| `-A` | `--atime` | `[+\|-]N` | none | | Filter files by access time in days (accepts leading hyphen). |
| `-y` | `--ctime` | `[+\|-]N` | none | | Filter files by change time in days (accepts leading hyphen). |
| | `--files0-from` | `FILE` | none | `--files-from` | Read NUL-terminated paths from `FILE` (`-` for stdin). |
| | `--files-from` | `FILE` | none | `--files0-from` | Read newline-terminated paths from `FILE` (`-` for stdin). |
| | `--collapse` | `PATH` (repeatable) | none | | Keep matching directories collapsed in display output (still scanned for total size). |
| `-m` | `--filetime` | `TIME` | none | | Directory "size" is max timestamp of child files. Values: `a`/`accessed`, `c`/`changed`, `m`/`modified`. |
| `-h` | `--help` | flag | | | Print usage help to stdout and exit 0. |
| `-V` | `--version` | flag | | | Print version string to stdout and exit 0. |

### 1.3 Environment variables

| Variable | Effect |
|---|---|
| `NO_COLOR` | When set (any value, including empty), disables colors unless `-C`/`--force-colors` is set. |
| `LS_COLORS` | Used to colorize filenames and directories when colors are enabled. |
| `XDG_CONFIG_HOME` | If non-empty and absolute, config auto-discovery checks `$XDG_CONFIG_HOME/dust/config.toml` instead of `$HOME/.config/dust/config.toml`. |
| `HOME` | Base directory for `$HOME/.dust.toml` and `$HOME/.config/dust/config.toml`. |

### 1.4 Config file discovery, keys, and precedence

Discovery order when `--config` is not passed:
1. `$HOME/.dust.toml`
2. `$XDG_CONFIG_HOME/dust/config.toml` (falling back to `$HOME/.config/dust/config.toml`)

First existing, valid file wins. Invalid auto-discovered files are silently skipped.
When `--config FILE` is passed:
- Missing file: prints `Config file "<FILE>" doesn't exists` to stderr and uses defaults.
- Invalid TOML: prints `Ignoring invalid config file '<FILE>': <err>` to stderr and uses defaults.

Supported TOML keys (kebab-case). Note four keys differ from their CLI long flag names:

| Config key | Type | Corresponding CLI flag | Merge rule (CLI vs config) |
|---|---|---|---|
| `display-full-paths` | bool | `--full-paths` | OR (`config \|\| cli`) |
| `display-apparent-size` | bool | `--apparent-size` | OR |
| `reverse` | bool | `--reverse` | OR |
| `no-colors` | bool | `--no-colors` | OR |
| `force-colors` | bool | `--force-colors` | OR |
| `dim` | bool | `--dim` | OR |
| `no-bars` | bool | `--no-percent-bars` | OR |
| `skip-total` | bool | `--skip-total` | OR |
| `screen-reader` | bool | `--screen-reader` | OR |
| `ignore-hidden` | bool | `--ignore-hidden` | OR |
| `limit-filesystem` | bool | `--limit-filesystem` | OR |
| `shared-blocks` | bool | `--shared-blocks` | OR |
| `only-dir` | bool | `--only-dir` | OR |
| `only-file` | bool | `--only-file` | OR |
| `disable-progress` | bool | `--no-progress` | OR |
| `bars-on-right` | bool | `--bars-on-right` | OR |
| `output-json` | bool | `--output-json` | OR |
| `print-errors` | bool | `--print-errors` | OR |
| `output-format` | string | `--output-format` | CLI overrides config |
| `min-size` | string | `--min-size` | CLI overrides config (if valid) |
| `depth` | u64 | `--depth` | CLI overrides config |
| `threads` | u64 | `--threads` | CLI overrides config |
| `number-of-lines` | u64 | `--number-of-lines` | CLI overrides config |
| `files0-from` | string | `--files0-from` | CLI `--files0-from` > CLI `--files-from` > config `files0-from` > config `files-from` |
| `files-from` | string | `--files-from` | See above |
| `collapse` | list of string | `--collapse` | CLI replaces config if present |
| `ignore-directory` | list of string | `--ignore-directory` | CLI replaces config if present |
| `invert-filter` | list of string | `--invert-filter` | CLI replaces config if present |

### 1.5 Exit codes

| Code | Condition |
|---|---|
| `0` | Normal completion, `-h`/`--help`, `-V`/`--version`, or `BrokenPipe` on stdout write (e.g. piped to `head`). |
| `1` | Invalid regex in `-e`/`-v`/`-I`; invalid `-M`/`-A`/`-y` value; unreadable `-I` file; Ctrl-C interrupt (`\nAborting`); or `tree.children.is_empty()` while `errors.file_not_found` is non-empty. |
| `2` | CLI argument parsing error (unknown flag, missing value, conflicting flags, invalid enum value). |

## 2. Core behavior

### 2.1 Input path preparation

1. Source selection:
   - If `--files0-from` or `--files-from` is set, read bytes from `FILE` (or stdin if `"-"`). Split on `'\0'` (filtering empty) or newlines. If stdin is empty or unreadable, print `No files provided, defaulting to current directory` to stderr and fall back to `["."]`. If file read fails, print `Failed to read file: <msg>` to stderr and fall back to `["."]`.
   - Otherwise use positional `PATH` args, or `["."]` if none given.
   - Discard any empty string entries.
2. Normalization and deduplication (`simplify_dir_names`):
   - Normalize each path by stripping repeated separators, interior `.` segments, and trailing separators/`.` segments.
   - If path A is an ancestor of path B (component-wise prefix, not string prefix: `src` is not a parent of `src_v2`), drop B and keep A.
   - Deduplicate identical normalized paths.

### 2.2 Filesystem traversal and metadata

1. Traversal model:
   - Iterative work-queue / parallel task graph (O(1) call stack depth regardless of directory nesting).
   - Each directory is read via `read_dir`. On `EINTR`, discard partial entries and retry (up to 999 retries across the run, then log skip to stderr).
   - Errors recorded into `RuntimeErrors`:
     - `PermissionDenied` / `InvalidInput` -> `no_permissions` (store directory path).
     - `NotFound` -> `file_not_found` (store error or missing root path).
     - Other -> `unknown_error`.
2. Symlinks:
   - A CLI root path that is a symlink is always followed (`stat` instead of `lstat`), even when `-L` is false.
   - Non-root entries: use `lstat` when `-L` is false (do not recurse into symlinked directories; report symlink's own metadata). Use `stat` and recurse into symlinked directories when `-L` is true.
3. Size calculation:
   - Default (allocated blocks): `reported = st_blocks * 512`. To avoid NTFS/pre-allocation overestimates: `target = div_ceil(st_size, st_blksize) * st_blksize`; `max_size = target + st_blksize * 65536`; `allocated = if reported > max_size { target } else { reported }`.
   - `-s` (`--apparent-size`): `st_size`.
   - `-f` (`--filecount`): `1` for files, `0` for directories (own size; directory total is sum of children). Unix fast-path: when `-f` is on, `-L` is off, and no metadata filter is active, synthesize `(0, Some((d_ino, parent_dev)), (0,0,0))` without calling `stat`.
   - `-m` (`--filetime`): file size field stores `|mtime|`, `|atime|`, or `|ctime|` (Unix epoch seconds). Directory size is `max(own_time, max(child.size))`.
4. One-file-system (`-x`):
   - Collect `st_dev` of each input root (following root symlink if `-L` is set).
   - During walk, ignore any entry whose `st_dev` is not in `allowed_filesystems`.
5. Hardlink and inode deduplication (`clean_inodes`):
   - Runs bottom-up after walking each root, sharing one `inodes: Set<(u64, u64)>` across all roots.
   - When `use_apparent_size` is `false`: if `node.inode_device` is `Some((ino, dev))` and `inodes.insert((ino, dev))` returns `false`, drop the node completely.
   - Sort children by `(ino, dev, name)` before recursing so first-visitor ownership is deterministic across parallel runs.
   - Directory `size` = `own_size + sum(child.size)` (or `max(own_size, max(child.size))` when `-m` is active).
6. Shared blocks (`--shared-blocks`, Phase 3):
   - Active only when `!use_apparent_size && !by_filecount && by_filetime.is_none()`.
   - Linux: cache `statfs.f_type` per `dev` (allowlist: btrfs `0x9123683e`, XFS `0x58465342`, OCFS2 `0x7461636f`, bcachefs `0xca451a4e`). Query `FS_IOC_FIEMAP` for extents with `FIEMAP_EXTENT_SHARED` and without `UNKNOWN|DELALLOC|ENCODED|DATA_INLINE`. Track per-device disjoint `[start, end)` byte ranges and subtract already-counted overlap from `own_size`.

### 2.3 Filtering rules

Filters applied during walk (`ignore_file` and `node_from_tuple`):
- `--ignore-directory` (`-X`): join each relative ignore path onto each simplified root; canonicalize absolute ignore paths. Drop matching entries (and subtrees).
- `--ignore-hidden` (`-i`): drop entries whose filename starts with `.`.
- `--filter` (`-e`): applies to files (regular files or symlinks whose target is a file). Keep only if at least one regex matches the full path string.
- `--invert-filter` (`-v`) + `--ignore-all-in-file` (`-I`): applies to files. Drop if any regex matches the full path string.
- Time filters (`-M`, `-A`, `-y`): applies to files. Let `midnight` be local 00:00:00 today in Unix seconds, `DAY = 86400`, `t = midnight - |n| * DAY`:
  - `+n`: `LessThan(t - DAY)` -> keep if `actual_time <= t - DAY` (filtered out when `actual_time > bound`).
  - `-n`: `GreaterThan(t)` -> keep if `actual_time >= t` (filtered out when `actual_time < bound`).
  - `n` (no sign): `Equal(t - DAY)` -> keep if `bound <= actual_time < bound + DAY`.
- Nodes filtered out in `node_from_tuple` get `size = 0`.

Filters applied during tree aggregation (`get_biggest`):
- `--min-size` (`-z`): parsed via `^([0-9]+)(\w*)$` using unit multipliers (`b`=1, `k`/`kib`=1024, `kb`=1000, `m`/`mib`=1024^2, `mb`=1000^2, etc.; case-insensitive). Rejects overflow and invalid values with stderr warning `Ignoring invalid min-size: <input>`. Keeps children with `child.size > min_size` (strictly greater).
- When `min_size` is `None` and a regex filter (`-e`/`-v`/`-I`) is active: keep child if `child.is_file || child.size > 0`.
- `--only-dir` (`-D`): keep child only if `child.depth == 0 || child.is_dir`.
- `--only-file` (`-F`): still push directories into heap so we descend into them, but only insert leaf/file nodes (`children.is_empty()`) into `allowed_nodes`; rebuild with `flat_rebuilder` directly under root.
- `--collapse`: join each collapse path onto each target dir; matching nodes are included in `allowed_nodes` if selected, but their children are not pushed onto the heap.

### 2.4 Top-N selection and file-type grouping

1. `get_biggest` (default mode):
   - 0 roots -> synthetic `(total)` with `size = 0`, `children = []`.
   - 1 root -> root is that node; push its children if `depth > 0`.
   - >1 roots -> disambiguate duplicate short basenames by appending `(<parent>)` up to 10 ancestor levels when `short_paths` is true; wrap under synthetic `(total)` node (size = sum, or max for `-m`); always push top-level nodes into heap regardless of `depth`.
   - Pop largest node from max-heap ordered by `(size, name, children)`. Record in `allowed_nodes` (subject to `-F`). If not collapsed and `depth > node.depth`, push eligible children. Repeat until `allowed_nodes.len() == number_of_lines` or heap is empty.
   - Rebuild into `DisplayNode` tree (`recursive_rebuilder`, or `flat_rebuilder` for `-F`). Sort each node's children descending by `(size, name, children)`.
2. `get_all_file_types` (`-t`):
   - Recursively visit all file nodes; bucket by extension (`".ext"` or `"(no extension)"`). Sum sizes (or take max for `-m`).
   - Sort buckets descending by `(size, extension)`.
   - Take first `max(n - 1, 1)` buckets. If more remain, fold them into `"(others)"` and re-sort descending by `(size, name)`.
   - Wrap under `"(total)"`.

### 2.5 Output rendering

1. Terminal dimensions:
   - Height: `max(tty_height, 30) - 10` (20 when not a TTY).
   - Width: `tty_width` (or `80` when not a TTY), overridden by `-w`.
2. Colors:
   - Enabled if `-C`, else disabled if `-c` or `NO_COLOR` is set or stdout is not a TTY, else enabled.
   - Largest sibling at each level prints its size in ANSI Red (`\x1b[31m`).
   - Filenames styled via `LS_COLORS` when colors are on.
   - `--dim` styles percent bars in ANSI DarkGray (`\x1b[90m`).
3. Number formatting (`human_readable_number`):
   - `count` -> plain decimal digits (tree view uses comma-separated thousands; JSON uses plain digits).
   - `filetime` -> local `%Y-%m-%dT%H:%M:%S` (19 chars).
   - Explicit unit (`b`, `k`/`kib`, `m`/`mib`, `g`/`gib`, `t`/`tib`, `kb`, `mb`, `gb`, `tb`) -> integer `size / unit` + suffix (`B`, `Ki`/`Mi`/`Gi`/`Ti`/`Pi` for IEC, `K`/`M`/`G`/`T`/`P` for SI).
   - Auto (`""` = IEC base 1024, `"si"` = SI base 1000): pick largest unit `<= size`. If `size / unit < 10`, format with 1 decimal place (`1.5Ki`), rounding `"10.0"` to `"10"`. Else integer (`512Ki`). Below 1 unit: `<size>B`.
4. Tree layout:
   - Note: `is_reversed = !options.reverse` (default prints root at bottom, smallest at top; `-r` prints root at top, largest first).
   - Tree glyphs `(is_reversed, is_last, has_children)`:
     - `(true, true, true)` -> `"┌─┴"`, `(true, true, false)` -> `"┌──"`
     - `(true, false, true)` -> `"├─┴"`, `(true, false, false)` -> `"├──"`
     - `(false, true, true)` -> `"└─┬"`, `(false, true, false)` -> `"└──"`
     - `(false, false, true)` -> `"├─┬"`, `(false, false, false)` -> `"├──"`
   - Indentation continuation replaces `┌─┴`/`┌──`/`└─┬`/`└──` with `"  "`, `├─┴`/`├─┬`/`├──` with `"│ "`, `─┴`/`─┬` with `" "`.
   - Width budget:
     - `left_width` = max formatted size width across tree (or 19 for `-m`, or comma-formatted root count for `-f`).
     - `allowed_width = terminal_width - left_width - 2` (assert `terminal_width > left_width + 2`).
     - `longest_name_width` = max over tree of `min(display_width(name) + 1 + indent_width, allowed_width)` (starting `indent_width = 3`, +2 per level; for `-R`, `display_width(name) + 1`).
     - `max_bar_length = if no_bars || longest_name_width + 7 >= allowed_width { 0 } else { allowed_width - longest_name_width - 7 }`.
   - Bar shading:
     - Palette: `['█', '▓', '▒', '░', ' ']` (indices 0..4).
     - Parent starts with `max_bar_length` copies of `'█'`.
     - Child at `level` fills `floor(chars_in_bar * (node.size / base_size))` cells with `'█'`; remaining cells that were `'█'` in the parent become `BLOCKS[5 - clamp(level, 1, 4)]`; other cells inherit the parent's shade.
     - Default (`bars_on_right = false`) anchors filled blocks on the left and parent shades on the right (e.g. `███████▒▒▒▒▒▒`); `-B` (`bars_on_right = true`) anchors filled blocks on the right and parent shades on the left (e.g. `▒▒▒▒▒▒███████`).
   - Line format:
     - Normal with bars: `<size> <indent> <padded_name>│<bar> │ <pct:>4>`
     - Normal without bars: `<size> <indent> <trimmed_name>` (trimmed by Unicode display width with `..` suffix if longer than `longest_name_width - indent_width`).
     - Filetime (`-m`): `<size> <indent><name>` (no space between indent and name, no bars).
     - Screen reader (`-R`): `<padded_name> <depth> <size> <pct:>4>`
5. JSON output (`-j`):
   - Recursive object: `{"size":"<formatted>","name":"<path>","children":[...]}` followed by `\n`.
   - Non-UTF-8 path bytes replaced with U+FFFD (`\u{FFFD}`).
6. Progress & error reporting:
   - Progress spinner on stderr (unless `-P`) updates every 100ms with `\rIndexing: <path> <files> files, <size> ... <spin>` and `\rPreparing: <path> <size> ... <spin>`, cleared with spaces + `\r` before errors are printed.
   - Error messages on stderr:
     - `No such file or directory: <comma-joined>`
     - `Did not have permissions for all directories (add --print-errors to see errors)` (or `Did not have permissions for directories: <comma-joined>` with `--print-errors`)
     - `Unknown Error: <comma-joined>`

## 3. Proposed Blood module architecture (`dustblood`)

### 3.1 Package & dependencies

Package root: `/home/agustin/repos/dust-blood/dustblood/`
- `package.blood` (`Package { name: "dustblood" }`)
- Blood official packages to evaluate/add:
  - `regex` (`[pure]`) for `-e`, `-v`, `-I`.
  - `toml` (`[pure]`) for config file parsing.
- Blood `std` modules used:
  - `std.sys.{Host, Fs, Stdio, Env, Clock}`, `std.os`, `std.path`, `std.json`, `std.text`, `std.bytes`, `std.sort`, `std.num`, `std.time`, `std.tasks`.

### 3.2 Module layout and ownership boundaries

Nine focused modules with an acyclic dependency graph so workers can build independent modules in parallel without file collisions:

```text
dustblood/
  package.blood
  src/
    types.blood       # Leaf: core structs, enums, Error types, Ordering helpers
    format.blood      # Pure: human_readable_number, min_size parser, commas, filetime ISO, wcwidth, stfu8
    cli.blood         # CLI arg parsing + help/version text -> CliOptions
    config.blood      # TOML loading + discovery + merging CliOptions & FileConfig -> ResolvedConfig
    platform.blood    # OS/FFI boundary: stat/lstat (blocks, ino, dev, times), tty size, isatty, FIEMAP
    walker.blood      # Directory walk, simplify_dir_names, filtering, clean_inodes, RuntimeErrors
    aggregate.blood   # get_biggest (top-N heap, collapse, dup names) + get_all_file_types (-t)
    display.blood     # Tree/bar/screen-reader/color rendering + JSON output
    main.blood        # Entry point: wire cli -> config -> walker -> aggregate -> display, exit codes
```

Dependency DAG (strictly top-to-bottom, no cycles):
- Layer 0 (no internal deps): `types.blood`, `format.blood`
- Layer 1 (depends on Layer 0): `cli.blood`, `platform.blood`
- Layer 2 (depends on Layers 0..1): `config.blood` (uses `types`, `format`, `cli`), `aggregate.blood` (uses `types`, `format`), `display.blood` (uses `types`, `format`, `platform`)
- Layer 3 (depends on Layers 0..2): `walker.blood` (uses `types`, `platform`, `format`)
- Layer 4 (entry): `main.blood` (orchestrates all modules)

### 3.3 Core data types and module contracts

All signatures follow Blood `v0.0.29` syntax (`pub`, bare borrow by default, `mut`/`move` explicit, `needs`/`fails` after `-> ReturnType`).

#### `types.blood`

```blood
pub enum OutputFormat {
    AutoIec,
    Si,
    Bytes,
    KiB,
    MiB,
    GiB,
    TiB,
    KB,
    MB,
    GB,
    TB,
}

pub enum FileTimeKind {
    Accessed,
    Changed,
    Modified,
}

pub enum TimeOp {
    Equal,
    LessThan,
    GreaterThan,
}

pub struct TimeFilter {
    pub op: TimeOp,
    pub bound_epoch: i64,
}

pub struct InodeDevice {
    pub ino: u64,
    pub dev: u64,
}

pub struct FileTimes {
    pub mtime: i64,
    pub atime: i64,
    pub ctime: i64,
}

pub struct EntryMeta {
    pub size: u64,
    pub inode_device: Option<InodeDevice>,
    pub times: FileTimes,
    pub is_dir: bool,
    pub is_file: bool,
    pub is_symlink: bool,
}

pub struct Node {
    pub name: str,
    pub size: u64,
    pub children: Vec<Node>,
    pub inode_device: Option<InodeDevice>,
    pub depth: u64,
    pub is_dir: bool,
    pub is_file: bool,
}

pub struct DisplayNode {
    pub size: u64,
    pub name: str,
    pub children: Vec<DisplayNode>,
}

pub struct RuntimeErrors {
    pub no_permissions: Set<str>,
    pub file_not_found: Set<str>,
    pub unknown_error: Set<str>,
    pub interrupted_count: u64,
}

pub enum DustError {
    CliUsage { message: str },
    InvalidRegex { pattern: str, detail: str },
    InvalidTimeFilter { value: str },
    Io { path: str, detail: str },
}

pub fn cmp_node(a: Node, b: Node) -> Ordering
pub fn cmp_display_node(a: DisplayNode, b: DisplayNode) -> Ordering
```

Note on `Node.is_dir` / `Node.is_file`: storing these booleans on `Node` during the walk avoids extra `stat` syscalls later in `aggregate.blood` (`-D`, `-t`, regex filter checks) and makes `aggregate.blood` 100% pure and unit-testable without a filesystem.

#### `format.blood` (pure)

```blood
pub struct UnitSpec {
    pub divisor: u64,
    pub suffix: str,
}

pub fn output_format_from_str(s: str) -> Option<OutputFormat>
pub fn unit_spec_for(fmt: OutputFormat) -> Option<UnitSpec>
pub fn parse_min_size(input: str) -> Option<u64>
pub fn human_readable_number(size: u64, fmt: OutputFormat) -> str
pub fn format_with_commas(n: u64) -> str
pub fn format_filetime_iso(epoch_secs: i64, utc_offset_secs: i64) -> str
pub fn display_width(s: str) -> u64
pub fn truncate_to_width(s: str, max_width: u64) -> str
pub fn printable_name(path: str, short_paths: bool) -> str
```

#### `cli.blood`

```blood
pub enum CliAction {
    Run { options: CliOptions },
    Help { text: str },
    Version { text: str },
}

pub struct CliOptions {
    pub depth: Option<u64>,
    pub threads: Option<u64>,
    pub config: Option<str>,
    pub number_of_lines: Option<u64>,
    pub full_paths: bool,
    pub ignore_directory: Option<Vec<str>>,
    pub ignore_all_in_file: Option<str>,
    pub dereference_links: bool,
    pub limit_filesystem: bool,
    pub apparent_size: bool,
    pub shared_blocks: bool,
    pub reverse: bool,
    pub no_colors: bool,
    pub force_colors: bool,
    pub dim: bool,
    pub no_percent_bars: bool,
    pub bars_on_right: bool,
    pub min_size: Option<str>,
    pub screen_reader: bool,
    pub skip_total: bool,
    pub filecount: bool,
    pub ignore_hidden: bool,
    pub invert_filter: Option<Vec<str>>,
    pub filter: Option<Vec<str>>,
    pub file_types: bool,
    pub terminal_width: Option<u64>,
    pub no_progress: bool,
    pub print_errors: bool,
    pub only_dir: bool,
    pub only_file: bool,
    pub output_format: Option<OutputFormat>,
    pub stack_size: Option<u64>,
    pub params: Option<Vec<str>>,
    pub output_json: bool,
    pub mtime: Option<str>,
    pub atime: Option<str>,
    pub ctime: Option<str>,
    pub files0_from: Option<str>,
    pub files_from: Option<str>,
    pub collapse: Option<Vec<str>>,
    pub filetime: Option<FileTimeKind>,
}

pub fn parse_args(args: [str]) -> CliAction fails { DustError }
```

#### `config.blood`

```blood
pub struct ResolvedConfig {
    pub depth: u64,
    pub threads: Option<u64>,
    pub number_of_lines: Option<u64>,
    pub full_paths: bool,
    pub ignore_directory: Vec<str>,
    pub ignore_all_in_file: Option<str>,
    pub dereference_links: bool,
    pub limit_filesystem: bool,
    pub apparent_size: bool,
    pub shared_blocks: bool,
    pub reverse: bool,
    pub no_colors: bool,
    pub force_colors: bool,
    pub dim: bool,
    pub no_bars: bool,
    pub bars_on_right: bool,
    pub min_size: Option<u64>,
    pub screen_reader: bool,
    pub skip_total: bool,
    pub filecount: bool,
    pub ignore_hidden: bool,
    pub invert_filter: Vec<str>,
    pub filter: Vec<str>,
    pub file_types: bool,
    pub terminal_width: Option<u64>,
    pub no_progress: bool,
    pub print_errors: bool,
    pub only_dir: bool,
    pub only_file: bool,
    pub output_format: OutputFormat,
    pub output_json: bool,
    pub mtime: Option<TimeFilter>,
    pub atime: Option<TimeFilter>,
    pub ctime: Option<TimeFilter>,
    pub path_list: Option<PathListSource>,
    pub collapse: Vec<str>,
    pub filetime: Option<FileTimeKind>,
    pub params: Vec<str>,
    pub warnings: Vec<str>,
}

pub struct PathListSource {
    pub path: str,
    pub nul_delimited: bool,
}

pub fn load_and_resolve(cli: CliOptions, local_midnight_epoch: i64) -> ResolvedConfig
    needs { std.sys.Fs, std.sys.Env }
    fails { DustError }
```

#### `platform.blood` (OS / FFI boundary)

```blood
pub struct TermSize {
    pub width: u64,
    pub height: u64,
}

pub fn stat_entry(path: str, use_apparent_size: bool, follow_links: bool) -> Option<EntryMeta>
    needs { std.os.Libc }

pub fn canonicalize_if_absolute(path: str) -> str
    needs { std.os.Libc }

pub fn terminal_size() -> Option<TermSize>
    needs { std.os.Libc }

pub fn is_stdout_tty() -> bool
    needs { std.os.Libc }

pub fn local_utc_offset_secs() -> i64
    needs { std.os.Libc }

pub fn local_midnight_epoch() -> i64
    needs { std.os.Libc }
```

#### `walker.blood`

```blood
pub struct WalkOptions {
    pub ignore_directories: Set<str>,
    pub filter_patterns: Vec<str>,
    pub invert_filter_patterns: Vec<str>,
    pub allowed_filesystems: Set<u64>,
    pub mtime: Option<TimeFilter>,
    pub atime: Option<TimeFilter>,
    pub ctime: Option<TimeFilter>,
    pub use_apparent_size: bool,
    pub by_filecount: bool,
    pub by_filetime: Option<FileTimeKind>,
    pub ignore_hidden: bool,
    pub follow_links: bool,
    pub threads: Option<u64>,
}

pub struct WalkResult {
    pub roots: Vec<Node>,
    pub errors: RuntimeErrors,
}

pub fn normalize_path(path: str) -> str
pub fn simplify_dir_names(dirs: [str]) -> Vec<str>
pub fn walk(dirs: [str], opts: WalkOptions) -> WalkResult
    needs { std.sys.Fs, std.os.Libc }
    fails { DustError }
```

#### `aggregate.blood` (pure)

```blood
pub struct AggregateOptions {
    pub min_size: Option<u64>,
    pub only_dir: bool,
    pub only_file: bool,
    pub number_of_lines: u64,
    pub depth: u64,
    pub using_a_filter: bool,
    pub short_paths: bool,
    pub by_filetime: Option<FileTimeKind>,
    pub keep_collapsed: Set<str>,
}

pub fn get_biggest(top_level_nodes: move Vec<Node>, opts: AggregateOptions) -> DisplayNode
pub fn get_all_file_types(top_level_nodes: [Node], limit: u64, by_filetime: Option<FileTimeKind>) -> DisplayNode
```

#### `display.blood`

```blood
pub struct DisplayOptions {
    pub short_paths: bool,
    pub is_reversed: bool,
    pub colors_on: bool,
    pub dim: bool,
    pub by_filecount: bool,
    pub by_filetime: Option<FileTimeKind>,
    pub is_screen_reader: bool,
    pub output_format: OutputFormat,
    pub bars_on_right: bool,
    pub no_bars: bool,
    pub skip_total: bool,
    pub terminal_width: u64,
    pub utc_offset_secs: i64,
    pub ls_colors_env: Option<str>,
}

pub fn render_tree(root: DisplayNode, opts: DisplayOptions) -> str
pub fn render_json(root: DisplayNode, opts: DisplayOptions) -> str
pub fn format_errors(errors: RuntimeErrors, print_errors: bool) -> str
```

Note: `display.blood` returns `str` (pure formatting, no I/O side effects) so every rendering mode (bars, reverse, screen reader, filetime, colors, Unicode width truncation, JSON) can be unit-tested directly against exact expected strings, while `main.blood` writes to `std.sys.Stdio.write_out` and handles broken pipe cleanly.

## 4. Phased implementation plan

### Phase 1: MVP core parity
Deliver a working `dustblood` binary that passes core directory-usage scenarios and matches `dust` output byte-for-byte on standard invocations:
- `types.blood`, `format.blood` (IEC/SI/fixed units, commas, width, truncation, printable names).
- `platform.blood` (Linux POSIX `lstat`/`stat` with `st_blocks * 512` + NTFS cap, `st_ino`/`st_dev`, timestamps, `TIOCGWINSZ`, `isatty`).
- `cli.blood` (full flag parser, `-h`/`-V`, conflict checks).
- `walker.blood` (`simplify_dir_names`, iterative traversal, root symlink following, `-L`, `-s`, `-x`, `-i`, `-f`, `-X`, `clean_inodes` hardlink dedup, `RuntimeErrors`).
- `aggregate.blood` (`get_biggest` top-N max-heap, `-d`, `-n`, `-D`, `-F`, `-z`, `--collapse`, duplicate top-level disambiguation).
- `display.blood` (tree glyphs, `-r`, shaded percent bars, `-b`, `-B`, `--skip-total`, `-p`, `-c`/`-C`/`NO_COLOR`, `--dim`, `-R`, `-j` JSON).
- `main.blood` (full wiring, exit codes 0/1/2, error printing, broken-pipe handling).

### Phase 2: Filtering, config, and secondary display modes
- `config.blood` (TOML parsing via `toml` package, `$HOME/.dust.toml` + XDG discovery, `--config`, full key merging).
- Regex filtering (`-e`, `-v`, `-I`) via `regex` package.
- Time filtering (`-M`, `-A`, `-y`) and filetime size mode (`-m a|c|m`).
- File-type grouping (`-t` in `aggregate.blood`).
- Input path lists (`--files-from`, `--files0-from` including stdin `-`).
- `LS_COLORS` filename styling in `display.blood`.

### Phase 3: Concurrency, progress, and platform extras
- Parallel directory walking (`-T`/`--threads`) using Blood concurrency primitives.
- Stderr progress spinner (100ms ticker, cleared before errors, disabled by `-P`).
- Ctrl-C signal handling (`\nAborting`, exit 1).
- `--shared-blocks` (Linux `statfs` + `FS_IOC_FIEMAP` byte-range deduplication).
- `-S`/`--stack-size` deprecation warning.
