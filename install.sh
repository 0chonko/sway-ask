#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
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
