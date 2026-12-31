#!/usr/bin/env python3
"""Differential oracle test harness comparing dustblood against Rust dust."""

from __future__ import annotations

import argparse
import dataclasses
import difflib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Optional


DEFAULT_REFERENCE = "/home/agustin/repos/dust-blood/dust/target/debug/dust"
DEFAULT_CANDIDATE = "/home/agustin/repos/dust-blood/dustblood/target/dustblood"
DUST_TESTS_DIR = Path("/home/agustin/repos/dust-blood/dust/tests")


@dataclasses.dataclass
class RunResult:
    returncode: int
    stdout: str
    stderr: str


@dataclasses.dataclass
class TestCase:
    name: str
    phase: int
    args: list[str]
    cwd: Optional[str] = None
    stdin: Optional[bytes] = None
    env_overrides: dict[str, Optional[str]] = dataclasses.field(default_factory=dict)
    mode: str = "exact"
    skip_reason: Optional[str] = None
    custom_check: Optional[Callable[[RunResult, RunResult], Optional[str]]] = None


def run_binary(
    binary: str,
    args: list[str],
    base_env: dict[str, str],
    cwd: Optional[str] = None,
    stdin: Optional[bytes] = None,
    env_overrides: Optional[dict[str, Optional[str]]] = None,
) -> RunResult:
    env = dict(base_env)
    if env_overrides:
        for k, v in env_overrides.items():
            if v is None:
                env.pop(k, None)
            else:
                env[k] = v

    proc = subprocess.run(
        [binary, *args],
        input=stdin,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        cwd=cwd,
        env=env,
        check=False,
    )
    return RunResult(
        returncode=proc.returncode,
        stdout=proc.stdout.decode("utf-8", errors="replace"),
        stderr=proc.stderr.decode("utf-8", errors="replace"),
    )


def format_diff(label: str, ref: str, cand: str) -> str:
    diff = difflib.unified_diff(
        ref.splitlines(keepends=True),
        cand.splitlines(keepends=True),
        fromfile=f"reference ({label})",
        tofile=f"candidate ({label})",
    )
    return "".join(diff)


def compare_results(case: TestCase, ref: RunResult, cand: RunResult) -> Optional[str]:
    if case.custom_check is not None:
        return case.custom_check(ref, cand)

    errors: list[str] = []
    if ref.returncode != cand.returncode:
        errors.append(
            f"exit code mismatch: reference={ref.returncode}, candidate={cand.returncode}"
        )

    if case.mode == "exact":
        if ref.stdout != cand.stdout:
            errors.append(format_diff("stdout", ref.stdout, cand.stdout))
        if ref.stderr != cand.stderr:
            errors.append(format_diff("stderr", ref.stderr, cand.stderr))
    elif case.mode == "json":
        if ref.stderr != cand.stderr:
            errors.append(format_diff("stderr", ref.stderr, cand.stderr))
        try:
            ref_obj = json.loads(ref.stdout)
        except json.JSONDecodeError as exc:
            errors.append(f"reference stdout invalid JSON: {exc}\n{ref.stdout}")
            ref_obj = None
        try:
            cand_obj = json.loads(cand.stdout)
        except json.JSONDecodeError as exc:
            errors.append(f"candidate stdout invalid JSON: {exc}\n{cand.stdout}")
            cand_obj = None
        if ref_obj is not None and cand_obj is not None and ref_obj != cand_obj:
            errors.append(
                format_diff(
                    "json",
                    json.dumps(ref_obj, indent=2, sort_keys=True) + "\n",
                    json.dumps(cand_obj, indent=2, sort_keys=True) + "\n",
                )
            )
    else:
        errors.append(f"unknown comparison mode: {case.mode}")

    return "\n".join(e for e in errors if e) if errors else None


class FixtureSuite:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.empty_home = root / "empty_home"
        self.empty_xdg = root / "empty_xdg"
        self.sized = root / "sized_tree"
        self.symlinks = root / "symlinks"
        self.timestamps = root / "timestamps"
        self.config_dir = root / "config_test"
        self.perms_dir = root / "perms"
        self.locked_dir = self.perms_dir / "locked"
        self.non_utf8_dir = root / "non_utf8"
        self.can_test_perms = False
        self.can_test_non_utf8 = False
        self.locked_paths: list[Path] = []
        self._build()

    def _write_sized(self, path: Path, size: int, byte: bytes = b"x") -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(byte * size)

    def _build(self) -> None:
        self.empty_home.mkdir(parents=True, exist_ok=True)
        self.empty_xdg.mkdir(parents=True, exist_ok=True)

        # 1. Deterministic sized tree (distinct file sizes avoid sibling tie-breaking)
        self._write_sized(self.sized / "alpha" / "big.txt", 12000)
        self._write_sized(self.sized / "alpha" / "mid.txt", 5000)
        self._write_sized(self.sized / "alpha" / "sub" / "small.log", 1500)
        self._write_sized(self.sized / "beta" / "doc.md", 8000)
        self._write_sized(self.sized / "beta" / "noext", 3000)
        self._write_sized(self.sized / "beta" / ".hidden_data", 2000)
        (self.sized / "empty_dir").mkdir(parents=True, exist_ok=True)
        self._write_sized(self.sized / "root_tiny.rs", 400)

        # 2. Symlinks and hardlinks
        soft = self.symlinks / "soft"
        self._write_sized(soft / "target.txt", 512)
        os.symlink(soft / "target.txt", soft / "the_link")

        hard = self.symlinks / "hard"
        self._write_sized(hard / "notes.txt", 5000)
        os.link(hard / "notes.txt", hard / "the_link")

        hard_a = self.symlinks / "hard_a"
        hard_b = self.symlinks / "hard_b"
        hard_b.mkdir(parents=True, exist_ok=True)
        self._write_sized(hard_a / "notes.txt", 5000)
        os.link(hard_a / "notes.txt", hard_b / "the_link")

        root_link = self.symlinks / "root_link"
        self._write_sized(root_link / "target" / "notes.txt", 256)
        os.symlink(root_link / "target", root_link / "dir_link")

        loop_dir = self.symlinks / "loop"
        loop_dir.mkdir(parents=True, exist_ok=True)
        os.symlink(loop_dir, loop_dir / "self_link")

        # 3. Controlled timestamps (midday UTC)
        self.timestamps.mkdir(parents=True, exist_ok=True)
        for name, size, epoch in [
            ("old_2020.log", 100, 1593604800),
            ("mid_2021.log", 200, 1625140800),
            ("new_2022.log", 300, 1656676800),
        ]:
            p = self.timestamps / name
            self._write_sized(p, size)
            os.utime(p, (epoch, epoch))

        yesterday = datetime.now(timezone.utc).date() - timedelta(days=1)
        yesterday_noon = datetime(
            yesterday.year, yesterday.month, yesterday.day, 12, 0, 0, tzinfo=timezone.utc
        ).timestamp()
        yp = self.timestamps / "yesterday.txt"
        self._write_sized(yp, 50)
        os.utime(yp, (yesterday_noon, yesterday_noon))

        now_ts = time.time()
        tp = self.timestamps / "today.txt"
        self._write_sized(tp, 80)
        os.utime(tp, (now_ts, now_ts))

        # 4. Config and ignore files
        self.config_dir.mkdir(parents=True, exist_ok=True)
        (self.config_dir / "dust.toml").write_text(
            "depth = 1\nreverse = true\nno-bars = true\n",
            encoding="utf-8",
        )
        (self.config_dir / "files0_cfg.toml").write_text(
            "files0-from = 'configured-list'\n",
            encoding="utf-8",
        )
        (self.config_dir / "configured-list").write_bytes(b"configured-target\0")
        (self.config_dir / "cli-list").write_bytes(b"cli-target\n")
        self._write_sized(self.config_dir / "configured-target", 100)
        self._write_sized(self.config_dir / "cli-target", 200)

        (self.config_dir / "ignore_valid.txt").write_text(
            "\\.log$\n^beta$\n", encoding="utf-8"
        )
        (self.config_dir / "ignore_invalid.txt").write_text(
            "[secret\n^other$\n", encoding="utf-8"
        )

        # 5. Unreadable directory (chmod 000)
        self.locked_dir.mkdir(parents=True, exist_ok=True)
        os.chmod(self.locked_dir, 0o000)
        self.locked_paths.append(self.locked_dir)
        try:
            os.listdir(self.locked_dir)
            # Running as root or FS ignores mode bits
            self.can_test_perms = False
        except PermissionError:
            self.can_test_perms = True

        # 6. Non-UTF-8 filename
        self.non_utf8_dir.mkdir(parents=True, exist_ok=True)
        bad_path = os.path.join(os.fsencode(self.non_utf8_dir), b"bad\xffname")
        try:
            with open(bad_path, "wb") as fh:
                fh.write(b"x")
            self.can_test_non_utf8 = True
        except OSError:
            self.can_test_non_utf8 = False

    def cleanup(self) -> None:
        for path in self.locked_paths:
            try:
                os.chmod(path, 0o755)
            except OSError:
                pass
        shutil.rmtree(self.root, ignore_errors=True)


def build_cases(fx: FixtureSuite) -> list[TestCase]:
    sized = str(fx.sized)
    test_dir = str(DUST_TESTS_DIR / "test_dir")
    test_dir2 = str(DUST_TESTS_DIR / "test_dir2")
    test_hidden = str(DUST_TESTS_DIR / "test_dir_hidden_entries")
    test_matching = str(DUST_TESTS_DIR / "test_dir_matching")
    test_unicode = str(DUST_TESTS_DIR / "test_dir_unicode")
    test_files_from = str(DUST_TESTS_DIR / "test_dir_files_from")
    dust_root = str(DUST_TESTS_DIR.parent)

    hard_a_file = str(fx.symlinks / "hard_a" / "notes.txt")
    hard_b_link = str(fx.symlinks / "hard_b" / "the_link")

    def check_hardlink_multi_arg(ref: RunResult, cand: RunResult) -> Optional[str]:
        if ref.returncode != cand.returncode:
            return f"exit code mismatch: ref={ref.returncode}, cand={cand.returncode}"
        if ref.stderr != cand.stderr:
            return format_diff("stderr", ref.stderr, cand.stderr)
        cand_has_a = hard_a_file in cand.stdout
        cand_has_b = hard_b_link in cand.stdout
        if cand_has_a == cand_has_b:
            return (
                f"expected exactly one of {hard_a_file} or {hard_b_link} in candidate stdout:\n"
                f"{cand.stdout}"
            )
        if len(ref.stdout.splitlines()) != len(cand.stdout.splitlines()):
            return format_diff("stdout", ref.stdout, cand.stdout)
        return None

    def check_invalid_regex(ref: RunResult, cand: RunResult) -> Optional[str]:
        errors: list[str] = []
        if ref.returncode != 1 or cand.returncode != 1:
            errors.append(
                f"expected exit code 1: reference={ref.returncode}, candidate={cand.returncode}"
            )
        if ref.stdout != cand.stdout:
            errors.append(format_diff("stdout", ref.stdout, cand.stdout))
        for label, stderr in [("reference", ref.stderr), ("candidate", cand.stderr)]:
            if "Ignoring bad value for regex" not in stderr:
                errors.append(
                    f"{label} stderr missing 'Ignoring bad value for regex': {stderr!r}"
                )
            if "[secret" not in stderr:
                errors.append(f"{label} stderr missing '[secret': {stderr!r}")
        return "\n".join(errors) if errors else None

    cases: list[TestCase] = [
        # =====================================================================
        # Phase 1: MVP core parity
        # =====================================================================
        TestCase("p1_default_sized", 1, ["-P", "-c", "-w", "80", sized]),
        TestCase("p1_default_width_fallback", 1, ["-P", "-c", sized]),
        TestCase("p1_reverse", 1, ["-P", "-c", "-w", "80", "-r", sized]),
        TestCase("p1_no_bars", 1, ["-P", "-c", "-w", "80", "-b", sized]),
        TestCase("p1_bars_on_right", 1, ["-P", "-c", "-w", "80", "-B", sized]),
        TestCase("p1_full_paths", 1, ["-P", "-c", "-w", "120", "-p", sized]),
        TestCase("p1_screen_reader", 1, ["-P", "-c", "-w", "80", "--screen-reader", sized]),
        TestCase("p1_depth_0", 1, ["-P", "-c", "-w", "80", "-d", "0", sized]),
        TestCase("p1_depth_1", 1, ["-P", "-c", "-w", "80", "-d", "1", sized]),
        TestCase("p1_depth_1_filecount", 1, ["-P", "-c", "-w", "80", "-d", "1", "-f", test_dir2]),
        TestCase("p1_depth_0_multi_arg", 1, ["-P", "-c", "-w", "80", "-d", "0", test_dir, test_dir2]),
        TestCase("p1_number_of_lines", 1, ["-P", "-c", "-w", "80", "-n", "4", sized]),
        TestCase(
            "p1_multi_arg_dedup",
            1,
            ["-P", "-c", "-w", "80", "-B", f"{test_dir}/many/", test_dir, test_dir],
        ),
        TestCase(
            "p1_skip_total",
            1,
            [
                "-P",
                "-c",
                "-w",
                "80",
                "--skip-total",
                f"{test_dir}/many/hello_file",
                f"{test_dir}/many/a_file",
            ],
        ),
        TestCase(
            "p1_duplicate_root_names",
            1,
            [
                "-P",
                "-c",
                "-w",
                "80",
                f"{test_matching}/dave/dup_name",
                f"{test_matching}/andy/dup_name",
            ],
        ),
        TestCase(
            "p1_duplicate_root_names_only_dir",
            1,
            [
                "-P",
                "-c",
                "-w",
                "80",
                "-D",
                f"{test_matching}/dave/dup_name",
                f"{test_matching}/andy/dup_name",
            ],
        ),
        TestCase("p1_unicode_width", 1, ["-P", "-c", "-w", "80", "-B", test_unicode]),
        TestCase("p1_long_and_substring_names", 1, ["-P", "-c", "-w", "80", "-B", test_dir2]),
        TestCase("p1_apparent_size", 1, ["-P", "-c", "-w", "80", "-s", "-b", sized]),
        TestCase("p1_filecount", 1, ["-P", "-c", "-w", "80", "-f", sized]),
        TestCase("p1_output_format_si", 1, ["-P", "-c", "-w", "80", "-s", "-o", "si", sized]),
        TestCase("p1_output_format_bytes", 1, ["-P", "-c", "-w", "80", "-s", "-o", "b", sized]),
        TestCase("p1_output_format_kib", 1, ["-P", "-c", "-w", "80", "-s", "-o", "k", sized]),
        TestCase("p1_output_format_kb", 1, ["-P", "-c", "-w", "80", "-s", "-o", "kb", sized]),
        TestCase("p1_min_size_bytes", 1, ["-P", "-c", "-w", "80", "-s", "-z", "4000", sized]),
        TestCase("p1_min_size_kib", 1, ["-P", "-c", "-w", "80", "-s", "-z", "4KiB", sized]),
        TestCase("p1_hidden_default", 1, ["-P", "-c", "-w", "80", test_hidden]),
        TestCase("p1_ignore_hidden", 1, ["-P", "-c", "-w", "80", "-i", test_hidden]),
        TestCase("p1_ignore_dir", 1, ["-P", "-c", "-w", "80", "-X", "dir_substring", test_dir2]),
        TestCase("p1_only_dir", 1, ["-P", "-c", "-w", "80", "-D", sized]),
        TestCase("p1_only_file", 1, ["-P", "-c", "-w", "80", "-s", "-F", sized]),
        TestCase("p1_collapse", 1, ["-P", "-c", "-w", "80", "--collapse", "alpha", sized]),
        TestCase("p1_json_basic", 1, ["-P", "-j", "-s", sized], mode="json"),
        TestCase(
            "p1_json_non_utf8",
            1,
            ["-P", "-j", str(fx.non_utf8_dir)],
            mode="json",
            skip_reason=None if fx.can_test_non_utf8 else "FS rejected non-UTF-8 filename",
        ),
        TestCase(
            "p1_symlink_soft",
            1,
            ["-P", "-c", "-p", "-s", "-w", "200", str(fx.symlinks / "soft")],
        ),
        TestCase(
            "p1_symlink_dereference",
            1,
            ["-P", "-c", "-p", "-s", "-L", "-w", "200", str(fx.symlinks / "soft")],
        ),
        TestCase(
            "p1_hardlink_single_dir",
            1,
            ["-P", "-c", "-p", "-w", "200", str(fx.symlinks / "hard")],
        ),
        TestCase(
            "p1_hardlink_multi_arg",
            1,
            [
                "-P",
                "-c",
                "-p",
                "-b",
                "-w",
                "200",
                str(fx.symlinks / "hard_a"),
                str(fx.symlinks / "hard_b"),
            ],
            custom_check=check_hardlink_multi_arg,
        ),
        TestCase(
            "p1_root_symlink_to_dir",
            1,
            ["-P", "-c", "-p", "-w", "200", str(fx.symlinks / "root_link" / "dir_link")],
        ),
        TestCase(
            "p1_recursive_symlink",
            1,
            ["-P", "-c", "-p", "-r", "-s", "-w", "200", str(fx.symlinks / "loop")],
        ),
        TestCase(
            "p1_empty_cli_path_arg",
            1,
            [
                "-P",
                "-c",
                "-b",
                "-d",
                "0",
                f"{test_files_from}/a_file",
                "",
                f"{test_files_from}/hello_file",
            ],
        ),
        TestCase("p1_missing_path_error", 1, ["-P", "-c", str(fx.root / "does_not_exist")]),
        TestCase(
            "p1_permission_denied_summary",
            1,
            ["-P", "-c", "-w", "80", str(fx.locked_dir)],
            skip_reason=None if fx.can_test_perms else "running as root or FS ignores chmod 000",
        ),
        TestCase(
            "p1_permission_denied_verbose",
            1,
            ["-P", "-c", "-w", "80", "--print-errors", str(fx.locked_dir)],
            skip_reason=None if fx.can_test_perms else "running as root or FS ignores chmod 000",
        ),
        TestCase(
            "p1_no_color_env",
            1,
            ["-P", "-w", "80", sized],
            env_overrides={"NO_COLOR": "1"},
        ),
        TestCase(
            "p1_force_color",
            1,
            ["-P", "-C", "-w", "80", sized],
            env_overrides={"LS_COLORS": ""},
        ),
        TestCase("p1_dim_flag", 1, ["-P", "-C", "--dim", "-w", "80", sized]),
        TestCase("p1_limit_filesystem", 1, ["-P", "-c", "-w", "80", "-x", sized]),
        # =====================================================================
        # Phase 2: Filtering, config, time, file types, files-from, LS_COLORS
        # =====================================================================
        TestCase("p2_regex_include_single", 2, ["-P", "-c", "-w", "80", "-e", "\\.txt$", sized]),
        TestCase(
            "p2_regex_include_multiple",
            2,
            ["-P", "-c", "-w", "80", "-e", "\\.txt$", "-e", "\\.md$", sized],
        ),
        TestCase(
            "p2_regex_include_nothing",
            2,
            ["-P", "-c", "-w", "80", "-e", "match_nothing$", sized],
        ),
        TestCase("p2_regex_invert_single", 2, ["-P", "-c", "-w", "80", "-f", "-v", "\\.txt$", sized]),
        TestCase(
            "p2_regex_invert_multiple",
            2,
            ["-P", "-c", "-w", "80", "-v", "alpha", "-v", "empty_dir", sized],
        ),
        TestCase(
            "p2_ignore_all_in_file_valid",
            2,
            ["-P", "-c", "-w", "80", "-I", str(fx.config_dir / "ignore_valid.txt"), sized],
        ),
        TestCase(
            "p2_ignore_all_in_file_invalid_regex",
            2,
            ["-P", "-c", "-w", "80", "-I", str(fx.config_dir / "ignore_invalid.txt"), sized],
            custom_check=check_invalid_regex,
        ),
        TestCase("p2_file_types", 2, ["-P", "-c", "-w", "80", "-s", "-t", sized]),
        TestCase(
            "p2_file_types_with_filetime",
            2,
            ["-P", "-c", "-w", "80", "-t", "-m", "m", str(fx.timestamps)],
        ),
        TestCase(
            "p2_filetime_modified",
            2,
            ["-P", "-c", "-w", "80", "-m", "m", str(fx.timestamps)],
        ),
        TestCase(
            "p2_json_filetime_modified",
            2,
            ["-P", "-j", "-m", "m", str(fx.timestamps)],
            mode="json",
        ),
        TestCase(
            "p2_mtime_filter_yesterday",
            2,
            ["-P", "-c", "-w", "80", "--mtime", "0", str(fx.timestamps)],
        ),
        TestCase(
            "p2_mtime_filter_older",
            2,
            ["-P", "-c", "-w", "80", "--mtime", "+30", str(fx.timestamps)],
        ),
        TestCase(
            "p2_files_from_file",
            2,
            ["-P", "-c", "-w", "80", "--files-from", "tests/test_dir_files_from/files_from.txt"],
            cwd=dust_root,
        ),
        TestCase(
            "p2_files0_from_file",
            2,
            ["-P", "-c", "-w", "80", "--files0-from", "tests/test_dir_files_from/files0_from.txt"],
            cwd=dust_root,
        ),
        TestCase(
            "p2_files_from_stdin_with_blanks",
            2,
            ["-P", "-c", "-w", "80", "--files-from", "-"],
            cwd=dust_root,
            stdin=b"tests/test_dir_files_from/a_file\n\ntests/test_dir_files_from/hello_file\n",
        ),
        TestCase(
            "p2_files0_from_stdin",
            2,
            ["-P", "-c", "-w", "80", "--files0-from", "-"],
            cwd=dust_root,
            stdin=b"tests/test_dir_files_from/a_file\0tests/test_dir_files_from/hello_file\0",
        ),
        TestCase(
            "p2_config_file_flags",
            2,
            ["-P", "-c", "-w", "80", "--config", str(fx.config_dir / "dust.toml"), sized],
        ),
        TestCase(
            "p2_config_files0_override_by_cli",
            2,
            [
                "-P",
                "-c",
                "-w",
                "80",
                "--config",
                str(fx.config_dir / "files0_cfg.toml"),
                "--files-from",
                "cli-list",
            ],
            cwd=str(fx.config_dir),
        ),
        TestCase(
            "p2_ls_colors_styling",
            2,
            ["-P", "-C", "-w", "80", sized],
            env_overrides={"LS_COLORS": "di=01;34:*.txt=01;32:*.rs=01;33"},
        ),
        TestCase("p2_threads_1", 2, ["-P", "-c", "-w", "80", "-T", "1", sized]),
    ]
    return cases


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Differential oracle comparing dustblood against Rust dust."
    )
    parser.add_argument(
        "--reference",
        default=DEFAULT_REFERENCE,
        help=f"Path to reference dust binary (default: {DEFAULT_REFERENCE})",
    )
    parser.add_argument(
        "--candidate",
        default=DEFAULT_CANDIDATE,
        help=f"Path to candidate dustblood binary (default: {DEFAULT_CANDIDATE})",
    )
    parser.add_argument(
        "--phase",
        choices=["1", "2", "all"],
        default="all",
        help="Phase to execute: 1 (MVP), 2 (extended flags), or all (default: all)",
    )
    parser.add_argument(
        "--filter",
        default="",
        help="Run only test cases whose name contains this substring (case-insensitive)",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Print executed command arguments for every test case",
    )
    parser.add_argument(
        "--keep-tmp",
        action="store_true",
        help="Keep the temporary fixture directory on exit for debugging",
    )
    args = parser.parse_args()

    args.reference = os.path.abspath(args.reference)
    args.candidate = os.path.abspath(args.candidate)

    for label, path in [("reference", args.reference), ("candidate", args.candidate)]:
        if not os.path.isfile(path) or not os.access(path, os.X_OK):
            print(f"ERROR: {label} binary not found or not executable: {path}", file=sys.stderr)
            return 2

    tmp_root = Path(tempfile.mkdtemp(prefix="dustblood-oracle-"))
    fx = FixtureSuite(tmp_root)
    try:
        base_env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "TZ": "UTC",
            "LC_ALL": "C.UTF-8",
            "HOME": str(fx.empty_home),
            "XDG_CONFIG_HOME": str(fx.empty_xdg),
            "LS_COLORS": "",
        }

        all_cases = build_cases(fx)
        selected: list[TestCase] = []
        for c in all_cases:
            if args.phase != "all" and str(c.phase) != args.phase:
                continue
            if args.filter and args.filter.lower() not in c.name.lower():
                continue
            selected.append(c)

        if not selected:
            print("ERROR: no test cases matched the given --phase / --filter", file=sys.stderr)
            return 2

        passed = 0
        failed = 0
        skipped = 0

        for case in selected:
            if case.skip_reason is not None:
                skipped += 1
                print(f"SKIP {case.name} ({case.skip_reason})")
                continue

            if args.verbose:
                print(f"RUN  {case.name}: {' '.join(case.args)}")

            ref_res = run_binary(
                args.reference,
                case.args,
                base_env,
                cwd=case.cwd,
                stdin=case.stdin,
                env_overrides=case.env_overrides,
            )
            cand_res = run_binary(
                args.candidate,
                case.args,
                base_env,
                cwd=case.cwd,
                stdin=case.stdin,
                env_overrides=case.env_overrides,
            )

            err = compare_results(case, ref_res, cand_res)
            if err is None:
                passed += 1
                print(f"PASS {case.name}")
            else:
                failed += 1
                print(f"FAIL {case.name}")
                print(f"  args: {case.args}")
                for line in err.splitlines():
                    print(f"  {line}")

        print(
            f"\nSummary (phase={args.phase}): "
            f"{passed} passed, {failed} failed, {skipped} skipped ({len(selected)} total)"
        )
        return 0 if failed == 0 else 1
    finally:
        if args.keep_tmp:
            print(f"Kept temporary fixtures at: {tmp_root}")
        else:
            fx.cleanup()


if __name__ == "__main__":
    sys.exit(main())
