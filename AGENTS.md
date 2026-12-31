# Agent Guide (`AGENTS.md`)

`dustblood` is a Blood implementation of `dust` (v1.2.8) installed as the `dustb` CLI. Read `ARCH.md` before editing code and `DECISIONS.md` before changing architecture or performance-sensitive paths.

## Prerequisites and installation

This repository requires the `blood` toolchain (`v0.0.28`) and `just`.

Build the release binary and install `dustb` to `~/.local/bin/dustb`:

```bash
just build
just install
```

Verify that `~/.local/bin` is on your `PATH` and the installed binary responds:

```bash
which dustb
dustb --version
```

## Common commands

- `just build`: compile the optimized release binary to `target/dustblood`.
- `just install`: build and install the binary to `~/.local/bin/dustb`.
- `just binary [tag]`: build, package (`target/dist/dustb-<tag>-<os>-<arch>.tar.gz` + `.sha256`), and upload the binary for the current OS and architecture to GitHub Releases via `gh` (defaults `tag` to `v<version>` from `package.blood`).
- `just lint`: run `blood check` and `blood lint` across all Blood sources.
- `just test`: run all unit tests with `blood test`.
- `just oracle`: build `target/dustblood` and run the differential oracle (`python3 tests/diff_oracle.py --phase all --candidate target/dustblood`) against `dust`.

## Documentation

- `ARCH.md`: module layout, acyclic dependency DAG, entry points, and data flow. Update it in the same commit whenever you add a feature or change entry points, files, commands, or data flow.
- `DECISIONS.md`: rationale for architectural choices and performance optimizations, including rejected experiments.
