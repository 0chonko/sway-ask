#!/usr/bin/env bash
set -euo pipefail

if [[ -n "${BASH_SOURCE[0]:-}" && -f "$(dirname -- "${BASH_SOURCE[0]}")/bin/sway-ask-chat" ]]; then
  cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
else
  if ! command -v curl >/dev/null; then
    printf 'Install curl or run bash install.sh from a checkout.\n' >&2
    exit 1
  fi
  ref="${SWAY_ASK_REF:-main}"
  tmp=$(mktemp -d)
  trap 'rm -rf -- "$tmp"' EXIT
  if ! curl -fsSL "https://github.com/0chonko/sway-ask/archive/$ref.tar.gz" | tar -xz -C "$tmp"; then
    printf 'Could not download and unpack Sway Ask ref: %s\n' "$ref" >&2
    exit 1
  fi
  cd -- "$tmp"/sway-ask-*
fi

bin_dir="$HOME/.local/bin"
config_dir="${XDG_CONFIG_HOME:-$HOME/.config}/sway-ask"
install -d "$bin_dir" "$config_dir"
install -m 755 bin/sway-ask bin/sway-ask-chat "$bin_dir/"
if [[ ! -e "$config_dir/config.toml" && ! -L "$config_dir/config.toml" ]]; then
  install -m 644 config.example.toml "$config_dir/config.toml"
fi

printf 'Installed in %s\nEdit %s, then add to your Sway config:\n\n' \
  "$bin_dir" "$config_dir/config.toml"
cat <<'EOF'
for_window [app_id="sway-ask"] floating enable, border pixel 2
bindsym $mod+Shift+a exec $HOME/.local/bin/sway-ask
EOF

if [[ ":$PATH:" != *":$bin_dir:"* ]]; then
  printf '\nAdd %s to PATH to run sway-ask by name.\n' "$bin_dir"
fi
