# Build the optimized dustblood binary
build:
    mkdir -p target
    blood build --release dustblood.main -o target/dustblood

# Run all unit tests
test:
    blood test

# Typecheck and lint all Blood sources
lint:
    blood check
    blood lint

# Run the differential oracle against Rust dust
oracle: build
    python3 tests/diff_oracle.py --phase all --candidate target/dustblood

# Build and install the global `dustb` CLI to ~/.local/bin/dustb
install: build
    mkdir -p "$HOME/.local/bin"
    install -m755 target/dustblood "$HOME/.local/bin/dustb"

# Build, package, and upload the `dustb` binary for the current OS/arch to GitHub Releases
binary tag="": build
    #!/usr/bin/env bash
    set -euo pipefail

    tag="{{ tag }}"
    if [ -z "$tag" ]; then
        version="$(awk -F'"' '/^[[:space:]]*version:[[:space:]]*"/ { print $2; exit }' package.blood)"
        if [ -z "$version" ]; then
            echo "error: could not parse version from package.blood" >&2
            exit 1
        fi
        tag="v${version}"
    fi

    raw_os="$(uname -s)"
    case "$raw_os" in
        Darwin) os="macos" ;;
        Linux) os="linux" ;;
        *) os="$(printf '%s' "$raw_os" | tr '[:upper:]' '[:lower:]')" ;;
    esac

    raw_arch="$(uname -m)"
    case "$raw_arch" in
        aarch64|arm64) arch="arm64" ;;
        x86_64) arch="x86_64" ;;
        *) arch="$raw_arch" ;;
    esac

    tmpdir="$(mktemp -d "${TMPDIR:-/tmp}/dustb-pkg.XXXXXX")"
    trap 'rm -rf "$tmpdir"' EXIT

    install -m755 target/dustblood "$tmpdir/dustb"

    mkdir -p target/dist
    archive="dustb-${tag}-${os}-${arch}.tar.gz"
    tarball="target/dist/${archive}"
    shafile="${tarball}.sha256"

    tar -czf "$tarball" -C "$tmpdir" dustb

    if command -v sha256sum >/dev/null 2>&1; then
        (cd target/dist && sha256sum "$archive" > "${archive}.sha256")
    elif command -v shasum >/dev/null 2>&1; then
        (cd target/dist && shasum -a 256 "$archive" > "${archive}.sha256")
    else
        echo "error: neither sha256sum nor shasum found" >&2
        exit 1
    fi

    if gh release view "$tag" >/dev/null 2>&1; then
        gh release upload "$tag" "$tarball" "$shafile" --clobber
    else
        gh release create "$tag" "$tarball" "$shafile" --title "dustb $tag" --generate-notes
    fi
