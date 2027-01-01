#!/bin/sh
# Installer for dustb (dustblood) prebuilt release binaries.
#
# Usage:
#   curl -fsSL https://raw.githubusercontent.com/eleqtrizit/dust-blood/main/install.sh | sh
#   curl -fsSL https://raw.githubusercontent.com/eleqtrizit/dust-blood/main/install.sh | sh -s -- --version v0.1.0
#   DUSTB_INSTALL_DIR=/usr/local/bin curl -fsSL https://raw.githubusercontent.com/eleqtrizit/dust-blood/main/install.sh | sh

set -eu

REPO="eleqtrizit/dust-blood"
VERSION="${DUSTB_VERSION:-}"
INSTALL_DIR="${DUSTB_INSTALL_DIR:-}"

usage() {
    cat <<'EOF'
Install dustb (dustblood) from GitHub Releases.

Usage:
  install.sh [--version TAG] [--dir DIR] [--help]

Options:
  -v, --version TAG   Release tag to install (e.g. v0.1.0 or 0.1.0). Defaults to latest.
  -d, --dir DIR       Installation directory. Defaults to "$HOME/.local/bin".
  -h, --help          Show this help message.

Environment variables:
  DUSTB_VERSION       Same as --version
  DUSTB_INSTALL_DIR   Same as --dir
EOF
}

say() {
    printf '%s\n' "$*"
}

err() {
    printf 'error: %s\n' "$*" >&2
    exit 1
}

need_cmd() {
    command -v "$1" >/dev/null 2>&1 || err "required command not found: $1"
}

parse_args() {
    while [ $# -gt 0 ]; do
        case "$1" in
            -v|--version)
                [ $# -ge 2 ] || err "$1 requires a value"
                VERSION="$2"
                shift 2
                ;;
            --version=*)
                VERSION="${1#--version=}"
                shift
                ;;
            -d|--dir)
                [ $# -ge 2 ] || err "$1 requires a value"
                INSTALL_DIR="$2"
                shift 2
                ;;
            --dir=*)
                INSTALL_DIR="${1#--dir=}"
                shift
                ;;
            -h|--help)
                usage
                exit 0
                ;;
            *)
                err "unknown argument: $1 (use --help for usage)"
                ;;
        esac
    done
}

detect_target() {
    raw_os="$(uname -s)"
    raw_arch="$(uname -m)"

    case "$raw_os" in
        Darwin) os="macos" ;;
        Linux) os="linux" ;;
        *)
            err "unsupported OS: $raw_os (supported prebuilt targets: macos-arm64, linux-x86_64, linux-arm64)"
            ;;
    esac

    case "$raw_arch" in
        aarch64|arm64) arch="arm64" ;;
        x86_64|amd64) arch="x86_64" ;;
        *)
            err "unsupported architecture: $raw_arch (supported prebuilt targets: macos-arm64, linux-x86_64, linux-arm64)"
            ;;
    esac

    target="${os}-${arch}"
    case "$target" in
        macos-arm64|linux-x86_64|linux-arm64) ;;
        *)
            err "no prebuilt dustb binary for ${target} (supported: macos-arm64, linux-x86_64, linux-arm64). See https://github.com/${REPO}#build-from-source"
            ;;
    esac

    printf '%s' "$target"
}

resolve_version() {
    if [ -n "$VERSION" ]; then
        case "$VERSION" in
            v*) printf '%s' "$VERSION" ;;
            *) printf 'v%s' "$VERSION" ;;
        esac
        return
    fi

    latest_url="$(curl -fsSLI -o /dev/null -w '%{url_effective}' "https://github.com/${REPO}/releases/latest")" \
        || err "failed to resolve latest release from GitHub"

    case "$latest_url" in
        */releases/tag/*)
            tag="${latest_url##*/releases/tag/}"
            tag="${tag%%\?*}"
            tag="${tag%%#*}"
            [ -n "$tag" ] || err "could not parse latest release tag from $latest_url"
            printf '%s' "$tag"
            ;;
        *)
            err "could not resolve latest release tag (got $latest_url)"
            ;;
    esac
}

sha256_file() {
    file="$1"
    if command -v sha256sum >/dev/null 2>&1; then
        sha256sum "$file" | awk '{ print $1 }'
    elif command -v shasum >/dev/null 2>&1; then
        shasum -a 256 "$file" | awk '{ print $1 }'
    elif command -v openssl >/dev/null 2>&1; then
        openssl dgst -sha256 "$file" | awk '{ print $NF }'
    else
        err "no SHA-256 tool found (need sha256sum, shasum, or openssl)"
    fi
}

main() {
    parse_args "$@"

    need_cmd curl
    need_cmd tar
    need_cmd awk
    need_cmd uname
    need_cmd mktemp

    if [ -z "$INSTALL_DIR" ]; then
        [ -n "${HOME:-}" ] || err "HOME is not set; pass --dir DIR or set DUSTB_INSTALL_DIR"
        INSTALL_DIR="${HOME}/.local/bin"
    fi

    target="$(detect_target)"
    tag="$(resolve_version)"
    archive="dustb-${tag}-${target}.tar.gz"
    base_url="https://github.com/${REPO}/releases/download/${tag}"

    tmpdir="$(mktemp -d "${TMPDIR:-/tmp}/dustb-install.XXXXXX")"
    tmp_bin=""
    cleanup() {
        rm -rf "$tmpdir"
        if [ -n "$tmp_bin" ] && [ -e "$tmp_bin" ]; then
            rm -f "$tmp_bin"
        fi
    }
    trap cleanup EXIT INT TERM

    say "Downloading ${archive} (${tag})..."
    curl -fsSL "${base_url}/${archive}" -o "${tmpdir}/${archive}" \
        || err "failed to download ${base_url}/${archive}"
    curl -fsSL "${base_url}/${archive}.sha256" -o "${tmpdir}/${archive}.sha256" \
        || err "failed to download ${base_url}/${archive}.sha256"

    expected_sha="$(awk '{ print tolower($1); exit }' "${tmpdir}/${archive}.sha256")"
    case "$expected_sha" in
        [0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f])
            ;;
        *)
            err "invalid SHA-256 checksum in ${archive}.sha256"
            ;;
    esac

    actual_sha="$(sha256_file "${tmpdir}/${archive}" | awk '{ print tolower($1) }')"
    if [ "$actual_sha" != "$expected_sha" ]; then
        err "SHA-256 mismatch for ${archive}: expected ${expected_sha}, got ${actual_sha}"
    fi
    say "Verified SHA-256: ${actual_sha}"

    mkdir -p "${tmpdir}/extract"
    tar -xzf "${tmpdir}/${archive}" -C "${tmpdir}/extract"
    [ -f "${tmpdir}/extract/dustb" ] || err "archive ${archive} did not contain dustb"

    mkdir -p "$INSTALL_DIR"
    tmp_bin="${INSTALL_DIR}/.dustb.tmp.$$"
    cp "${tmpdir}/extract/dustb" "$tmp_bin"
    chmod 0755 "$tmp_bin"
    mv -f "$tmp_bin" "${INSTALL_DIR}/dustb"
    tmp_bin=""

    installed_ver="$("${INSTALL_DIR}/dustb" --version 2>/dev/null || true)"
    if [ -n "$installed_ver" ]; then
        say "Installed ${installed_ver} to ${INSTALL_DIR}/dustb"
    else
        say "Installed dustb (${tag}) to ${INSTALL_DIR}/dustb"
    fi

    case ":${PATH:-}:" in
        *":${INSTALL_DIR}:"*) ;;
        *)
            say ""
            say "Add ${INSTALL_DIR} to your PATH to run 'dustb' directly:"
            say "  export PATH=\"${INSTALL_DIR}:\$PATH\""
            ;;
    esac
}

main "$@"
