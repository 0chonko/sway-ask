#!/usr/bin/env bash
set -euo pipefail

if [[ -n "${BASH_SOURCE[0]:-}" ]]; then
  cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
  if [[ ! -f bin/sway-ask || ! -f bin/sway-ask-chat ]]; then
    printf 'Run bash install.sh from a complete Sway Ask checkout or source archive.\n' >&2
    exit 1
  fi
else
  ref="${SWAY_ASK_REF:-main}"
  for cmd in curl tar; do
    command -v "$cmd" >/dev/null || { printf 'Missing dependency: %s\n' "$cmd" >&2; exit 1; }
  done
  tmp=$(mktemp -d)
  trap 'rm -rf -- "$tmp"' EXIT
  if ! curl -gfsSL "https://github.com/0chonko/sway-ask/archive/$ref.tar.gz" | tar -xz -C "$tmp"; then
    printf 'Could not download and unpack Sway Ask ref: %s\n' "$ref" >&2
    exit 1
  fi
  cd -- "$tmp"/sway-ask-*
fi

bin_dir="$HOME/.local/bin"
config_dir="${XDG_CONFIG_HOME:-$HOME/.config}/sway-ask"
install -d "$bin_dir" "$config_dir"
install -m 755 bin/sway-ask bin/sway-ask-chat "$bin_dir/"
if [[ -f bin/sway-ask-kwin ]]; then
  install -m 755 bin/sway-ask-kwin "$bin_dir/"
fi
printf 'Installed in %s\nOn Sway, add these lines to your config:\n\n' \
  "$bin_dir"
cat <<'EOF'
for_window [app_id="sway-ask"] floating enable, border pixel 2, move scratchpad
bindsym $mod+Shift+a exec $HOME/.local/bin/sway-ask
EOF

if [[ ":$PATH:" != *":$bin_dir:"* ]]; then
  printf '\nAdd %s to PATH to run sway-ask by name.\n' "$bin_dir"
fi
