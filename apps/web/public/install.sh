#!/bin/sh
# FigSmith verified one-line installer (macOS Desktop .dmg & Linux static HPC CLI)
# Source: https://github.com/jameshyojaelee/FigSmith
#
# Usage:
#   curl -fsSL https://jameshyojaelee.github.io/FigSmith/install.sh | sh
#
# Optional environment overrides:
#   FIGSMITH_VERSION=v0.4.0       Pin a specific release tag (default: latest)
#   FIGSMITH_ARCH=arm64|x64       Override auto-detected CPU architecture
#   FIGSMITH_APP_DIR=/Applications  Override macOS .app install directory
#   FIGSMITH_BIN_DIR=~/.local/bin   Override Linux CLI install directory
#   FIGSMITH_DRY_RUN=1            Verify download & SHA-256 without installing

set -eu

REPO="jameshyojaelee/FigSmith"
VERSION="${FIGSMITH_VERSION:-latest}"

if [ "$VERSION" = "latest" ]; then
  BASE_URL="https://github.com/${REPO}/releases/latest/download"
else
  BASE_URL="https://github.com/${REPO}/releases/download/${VERSION}"
fi

log() {
  printf '%s\n' "$*"
}

fail() {
  printf 'Error: %s\n' "$*" >&2
  exit 1
}

need_cmd() {
  command -v "$1" >/dev/null 2>&1 || fail "Required command '$1' was not found on PATH."
}

need_cmd curl
need_cmd uname

OS="$(uname -s)"
RAW_ARCH="$(uname -m)"

detect_arch() {
  if [ -n "${FIGSMITH_ARCH:-}" ]; then
    case "$FIGSMITH_ARCH" in
      arm64|aarch64) printf 'arm64' ;;
      x64|x86_64|amd64) printf 'x64' ;;
      *) fail "Unsupported FIGSMITH_ARCH='$FIGSMITH_ARCH' (expected arm64 or x64)." ;;
    esac
    return
  fi

  case "$RAW_ARCH" in
    arm64|aarch64)
      printf 'arm64'
      ;;
    x86_64|amd64)
      # If running Terminal under Rosetta 2 on Apple Silicon, prefer native arm64.
      if [ "$OS" = "Darwin" ] && [ "$(sysctl -in sysctl.proc_translated 2>/dev/null || printf '0')" = "1" ]; then
        printf 'arm64'
      else
        printf 'x64'
      fi
      ;;
    *)
      fail "Unsupported CPU architecture '$RAW_ARCH'."
      ;;
  esac
}

ARCH="$(detect_arch)"
TMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/figsmith-install.XXXXXX")"
MOUNT_DIR=""

cleanup() {
  if [ -n "$MOUNT_DIR" ] && [ -d "$MOUNT_DIR" ]; then
    hdiutil detach "$MOUNT_DIR" -quiet >/dev/null 2>&1 || hdiutil detach "$MOUNT_DIR" -force -quiet >/dev/null 2>&1 || true
  fi
  rm -rf "$TMP_DIR"
}
trap cleanup EXIT INT TERM

sha256_file() {
  if command -v shasum >/dev/null 2>&1; then
    shasum -a 256 "$1" | awk '{print $1}'
  elif command -v sha256sum >/dev/null 2>&1; then
    sha256sum "$1" | awk '{print $1}'
  else
    fail "Neither 'shasum' nor 'sha256sum' is available to verify SHA-256."
  fi
}

verify_asset() {
  asset_name="$1"
  asset_path="$2"
  sums_path="$TMP_DIR/SHA256SUMS.txt"

  log "Fetching SHA256SUMS.txt..."
  curl -fsSL --retry 3 --proto '=https' --tlsv1.2 "${BASE_URL}/SHA256SUMS.txt" -o "$sums_path" \
    || fail "Could not download SHA256SUMS.txt from ${BASE_URL}/SHA256SUMS.txt"

  expected="$(awk -v target="$asset_name" '
    {
      f = $2
      sub(/^\*/, "", f)
      sub(/^\.\//, "", f)
      if (f == target) { print tolower($1); exit }
    }
  ' "$sums_path")"

  [ -n "$expected" ] || fail "No SHA-256 entry for '${asset_name}' found in SHA256SUMS.txt."

  actual="$(sha256_file "$asset_path" | tr 'A-F' 'a-f')"
  if [ "$actual" != "$expected" ]; then
    fail "SHA-256 mismatch for ${asset_name}!
  expected: ${expected}
  actual:   ${actual}"
  fi
  log "SHA-256 verified: ${actual}"
}

install_macos() {
  need_cmd hdiutil
  need_cmd ditto

  asset="FigSmith-macOS-${ARCH}.dmg"
  dmg_path="${TMP_DIR}/${asset}"

  log "Downloading ${asset} (${VERSION})..."
  curl -fL --progress-bar --retry 3 --proto '=https' --tlsv1.2 "${BASE_URL}/${asset}" -o "$dmg_path" \
    || fail "Download failed: ${BASE_URL}/${asset}"

  verify_asset "$asset" "$dmg_path"

  if [ "${FIGSMITH_DRY_RUN:-0}" = "1" ]; then
    log "Dry run complete: ${asset} downloaded and SHA-256 verified."
    return 0
  fi

  MOUNT_DIR="${TMP_DIR}/mnt"
  mkdir -p "$MOUNT_DIR"
  log "Mounting disk image..."
  hdiutil attach -nobrowse -readonly -quiet -mountpoint "$MOUNT_DIR" "$dmg_path" \
    || fail "Failed to mount ${asset}."

  src_app="${MOUNT_DIR}/FigSmith.app"
  [ -d "$src_app" ] || fail "FigSmith.app not found inside ${asset}."

  if [ -n "${FIGSMITH_APP_DIR:-}" ]; then
    dest_dir="$FIGSMITH_APP_DIR"
  elif [ -w "/Applications" ]; then
    dest_dir="/Applications"
  else
    dest_dir="${HOME}/Applications"
    mkdir -p "$dest_dir"
    log "Note: /Applications is not writable; installing to ${dest_dir}."
  fi

  dest_app="${dest_dir}/FigSmith.app"
  log "Installing to ${dest_app}..."
  rm -rf "$dest_app"
  ditto "$src_app" "$dest_app"

  # Ensure zero quarantine extended attributes so macOS opens cleanly on first launch.
  if command -v xattr >/dev/null 2>&1; then
    xattr -cr "$dest_app" 2>/dev/null || true
  fi

  hdiutil detach "$MOUNT_DIR" -quiet >/dev/null 2>&1 || true
  MOUNT_DIR=""

  log ""
  log "FigSmith installed successfully to ${dest_app}"
  log "Launch from Applications or run:  open -a \"${dest_app}\""
}

install_linux_cli() {
  need_cmd tar

  asset="figsmith-hpc-linux-${ARCH}.tar.gz"
  tar_path="${TMP_DIR}/${asset}"

  log "Downloading static Linux CLI ${asset} (${VERSION})..."
  curl -fL --progress-bar --retry 3 --proto '=https' --tlsv1.2 "${BASE_URL}/${asset}" -o "$tar_path" \
    || fail "Download failed: ${BASE_URL}/${asset}"

  verify_asset "$asset" "$tar_path"

  if [ "${FIGSMITH_DRY_RUN:-0}" = "1" ]; then
    log "Dry run complete: ${asset} downloaded and SHA-256 verified."
    return 0
  fi

  extract_dir="${TMP_DIR}/extract"
  mkdir -p "$extract_dir"
  tar -xzf "$tar_path" -C "$extract_dir"

  bin_src="$(find "$extract_dir" -maxdepth 3 -type f -name figsmith | head -n 1)"
  [ -n "$bin_src" ] || fail "figsmith binary not found inside ${asset}."

  dest_dir="${FIGSMITH_BIN_DIR:-${HOME}/.local/bin}"
  mkdir -p "$dest_dir"
  cp "$bin_src" "${dest_dir}/figsmith"
  chmod 755 "${dest_dir}/figsmith"

  log ""
  log "FigSmith CLI installed to ${dest_dir}/figsmith"
  log "Verify with:  ${dest_dir}/figsmith --version"
}

case "$OS" in
  Darwin)
    install_macos
    ;;
  Linux)
    install_linux_cli
    ;;
  *)
    fail "Unsupported OS '${OS}'. Download installers directly at https://jameshyojaelee.github.io/FigSmith/download/"
    ;;
esac
