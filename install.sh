#!/usr/bin/env bash
set -euo pipefail

bind_hotkey=0
for arg in "$@"; do
  case "$arg" in
    --bind) bind_hotkey=1 ;;
    --help|-h)
      printf 'Usage: bash install.sh [--bind]\nInstall Sway Ask to ~/.local/bin. Pass --bind to add the default Super+O shortcut.\n'
      exit 0 ;;
    *) printf 'Unknown argument: %s\n' "$arg" >&2; exit 1 ;;
  esac
done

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

detect_desktop() {
  local current=${XDG_CURRENT_DESKTOP:-}
  case ":${current,,}:" in
    *:hyprland:*) printf 'hyprland\n' ;;
    *:kde:*|*:plasma:*) printf 'plasma\n' ;;
    *:sway:*) printf 'sway\n' ;;
    *) [[ -n "${HYPRLAND_INSTANCE_SIGNATURE:-}" ]] && printf 'hyprland\n' || printf 'sway\n' ;;
  esac
}

if (( bind_hotkey )); then
  desktop=$(detect_desktop)
  case "$desktop" in
    plasma)
      app_dir="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
      install -d "$app_dir"
      cat >"$app_dir/sway-ask.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Sway Ask
Comment=Toggle an AI chat panel
Exec=$bin_dir/sway-ask
Icon=utilities-terminal
Terminal=false
Categories=Utility;
X-KDE-GlobalAccel-CommandShortcut=true
EOF
      kwrite=$(command -v kwriteconfig6 || command -v kwriteconfig5 || true)
      if [[ -z "$kwrite" ]]; then
        printf 'Installed in %s, but kwriteconfig6/kwriteconfig5 not found; bind Meta+O in System Settings.\n' "$bin_dir" >&2
      else
        "$kwrite" --file kglobalshortcutsrc --group services --group sway-ask.desktop --key _launch Meta+O
        command -v kbuildsycoca6 >/dev/null && kbuildsycoca6 >/dev/null 2>&1 || true
        printf 'Installed in %s and bound Meta+O for Plasma. Log out and back in to activate the shortcut.\n' "$bin_dir"
      fi
      ;;
    hyprland)
      hypr_cfg="${XDG_CONFIG_HOME:-$HOME/.config}/hypr/conf/keybindings/default.lua"
      [[ -f "$hypr_cfg" ]] || hypr_cfg="${XDG_CONFIG_HOME:-$HOME/.config}/hypr/hyprland.lua"
      if [[ -f "$hypr_cfg" ]] && grep -q 'sway-ask' "$hypr_cfg"; then
        printf 'Installed in %s (Hyprland binding already present in %s).\n' "$bin_dir" "$hypr_cfg"
      else
        install -d "$(dirname "$hypr_cfg")"
        printf '\nhl.bind("SUPER + O", hl.dsp.exec_cmd(os.getenv("HOME") .. "/.local/bin/sway-ask"))\n' >>"$hypr_cfg"
        command -v hyprctl >/dev/null && hyprctl reload >/dev/null 2>&1 || true
        printf 'Installed in %s and bound SUPER + O in %s.\n' "$bin_dir" "$hypr_cfg"
      fi
      ;;
    sway)
      sway_cfg="${XDG_CONFIG_HOME:-$HOME/.config}/sway/config"
      if [[ -f "$sway_cfg" ]] && grep -q 'sway-ask' "$sway_cfg"; then
        printf 'Installed in %s (Sway binding already present in %s).\n' "$bin_dir" "$sway_cfg"
      else
        install -d "$(dirname "$sway_cfg")"
        cat >>"$sway_cfg" <<'EOF'

for_window [app_id="sway-ask"] floating enable, border pixel 2, move scratchpad
bindsym $mod+o exec $HOME/.local/bin/sway-ask
EOF
        command -v swaymsg >/dev/null && swaymsg reload >/dev/null 2>&1 || true
        printf 'Installed in %s and bound $mod+o in %s.\n' "$bin_dir" "$sway_cfg"
      fi
      ;;
  esac
else
  printf 'Installed in %s\nOn Sway, add these lines to your config:\n\n' \
    "$bin_dir"
  cat <<'EOF'
for_window [app_id="sway-ask"] floating enable, border pixel 2, move scratchpad
bindsym $mod+o exec $HOME/.local/bin/sway-ask
EOF
fi

if [[ ":$PATH:" != *":$bin_dir:"* ]]; then
  printf '\nAdd %s to PATH to run sway-ask by name.\n' "$bin_dir"
fi
