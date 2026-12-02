#!/usr/bin/env bash
set -euo pipefail

bind_hotkey=0
install_deps=0
for arg in "$@"; do
  case "$arg" in
    --bind) bind_hotkey=1 ;;
    --install-deps) install_deps=1 ;;
    --help|-h)
      printf 'Usage: bash install.sh [--bind] [--install-deps]\nInstall Sway Ask to ~/.local/bin. Pass --bind to add Super+O, --install-deps to install missing runtime packages.\n'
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

desktop=$(detect_desktop)

check_deps() {
  local missing=()
  command -v foot >/dev/null || missing+=(foot)
  command -v flock >/dev/null || missing+=(flock)
  if ! command -v python3 >/dev/null; then
    missing+=(python3 prompt_toolkit)
  elif ! python3 -c 'import prompt_toolkit' 2>/dev/null; then
    missing+=(prompt_toolkit)
  fi
  if [[ "$desktop" == plasma ]]; then
    if ! python3 -c 'import dbus, gi' 2>/dev/null &&
       ! { [[ -x /usr/bin/python3 ]] && /usr/bin/python3 -c 'import dbus, gi' 2>/dev/null; }; then
      missing+=(dbus_gi)
    fi
  else
    command -v jq >/dev/null || missing+=(jq)
  fi
  (( ${#missing[@]} == 0 )) && return 0

  local pm="" pkgs=() item
  if command -v apt-get >/dev/null; then
    pm=apt
  elif command -v dnf >/dev/null; then
    pm=dnf
  elif command -v pacman >/dev/null; then
    pm=pacman
  fi

  for item in "${missing[@]}"; do
    case "$pm:$item" in
      *:foot) pkgs+=(foot) ;;
      *:flock) pkgs+=(util-linux) ;;
      *:jq) pkgs+=(jq) ;;
      apt:python3|dnf:python3) pkgs+=(python3) ;;
      pacman:python3) pkgs+=(python) ;;
      apt:prompt_toolkit|dnf:prompt_toolkit) pkgs+=(python3-prompt-toolkit) ;;
      pacman:prompt_toolkit) pkgs+=(python-prompt_toolkit) ;;
      apt:dbus_gi) pkgs+=(python3-dbus python3-gi) ;;
      dnf:dbus_gi) pkgs+=(python3-dbus python3-gobject-base) ;;
      pacman:dbus_gi) pkgs+=(python-dbus python-gobject) ;;
    esac
  done

  if (( install_deps )); then
    if [[ -z "$pm" ]]; then
      printf 'Missing dependencies (%s) and no supported package manager (apt/dnf/pacman) found.\n' "${missing[*]}" >&2
      exit 1
    fi
    local sudo_cmd=()
    (( EUID != 0 )) && command -v sudo >/dev/null && sudo_cmd=(sudo)
    local tty_in=/dev/stdin
    [[ ! -t 0 ]] && { : </dev/tty; } 2>/dev/null && tty_in=/dev/tty
    case "$pm" in
      apt) "${sudo_cmd[@]}" apt-get update <"$tty_in" && "${sudo_cmd[@]}" apt-get install -y "${pkgs[@]}" <"$tty_in" ;;
      dnf) "${sudo_cmd[@]}" dnf install -y "${pkgs[@]}" <"$tty_in" ;;
      pacman) "${sudo_cmd[@]}" pacman -S --needed "${pkgs[@]}" <"$tty_in" ;;
    esac
  else
    printf '\nMissing runtime dependencies: %s\n' "${missing[*]}"
    case "$pm" in
      apt) printf 'Install them with:\n  sudo apt-get update && sudo apt-get install -y %s\n' "${pkgs[*]}" ;;
      dnf) printf 'Install them with:\n  sudo dnf install -y %s\n' "${pkgs[*]}" ;;
      pacman) printf 'Install them with:\n  sudo pacman -S --needed %s\n' "${pkgs[*]}" ;;
      *) printf 'Or re-run with --install-deps on Debian/Ubuntu, Fedora, or Arch.\n' ;;
    esac
  fi
}

if (( bind_hotkey )); then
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

check_deps

if [[ ":$PATH:" != *":$bin_dir:"* ]]; then
  printf '\nAdd %s to PATH to run sway-ask by name.\n' "$bin_dir"
fi
