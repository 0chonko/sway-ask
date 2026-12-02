#!/usr/bin/env bash
set -euo pipefail

desktop=$1
mkdir -p "$HOME/.config" "$XDG_RUNTIME_DIR"
chmod 700 "$XDG_RUNTIME_DIR"

cat > "$HOME/parent.conf" <<'EOF'
xwayland disable
output HEADLESS-1 resolution 1600x1000
EOF
if [[ "$desktop" == sway ]]; then
  cat >> "$HOME/parent.conf" <<'EOF'
set $mod Mod4
for_window [app_id="sway-ask"] floating enable, border pixel 2, move scratchpad
bindsym $mod+Shift+a exec $HOME/.local/bin/sway-ask
EOF
fi

cleanup() {
  for pid in $(jobs -pr); do kill "$pid" 2>/dev/null || true; done
}
trap cleanup EXIT
trap 'exit 0' TERM INT
bash /src/install.sh
python3 -u -c '
import json
from pathlib import Path
from tests.chat_stub import chat_stub

with chat_stub("Sway Ask lab reply") as (port, requests):
    print(f"http://127.0.0.1:{port}/v1")
    Path.home().joinpath(".config/sway-ask/config.toml").write_text(
        f"base_url = \"http://127.0.0.1:{port}/v1\"\nmodel = \"ui-test\"\n"
    )
    while True:
        print(json.dumps(requests.get()))
' > "$HOME/endpoint" &
renderer=pixman
[[ "$desktop" == hyprland ]] && renderer=gles2
WLR_BACKENDS=headless WLR_HEADLESS_OUTPUTS=1 WLR_RENDERER="$renderer" \
  WLR_LIBINPUT_NO_DEVICES=1 sway -c "$HOME/parent.conf" &
parent=$!
printf '%s\n' "$parent" > "$XDG_RUNTIME_DIR/parent.pid"
export WAYLAND_DISPLAY=wayland-1
for _ in {1..100}; do
  [[ -S "$XDG_RUNTIME_DIR/$WAYLAND_DISPLAY" ]] && break
  kill -0 "$parent"
  sleep .1
done
test -S "$XDG_RUNTIME_DIR/$WAYLAND_DISPLAY"

case "$desktop" in
  sway) wait "$parent" ;;
  hyprland)
    cat > "$HOME/hyprland.lua" <<'EOF'
hl.monitor({ output = "", mode = "preferred", position = "auto", scale = 1 })
hl.bind("SUPER + SHIFT + A", hl.dsp.exec_cmd(os.getenv("HOME") .. "/.local/bin/sway-ask"))
hl.config({ debug = { enable_stdout_logs = true } })
EOF
    dbus-run-session -- Hyprland --config "$HOME/hyprland.lua" &
    wait "$!"
    ;;
  plasma)
    mkdir -p "$HOME/.local/share/kwin/scripts/sway-ask-lab/contents/code"
    package="$HOME/.local/share/kwin/scripts/sway-ask-lab"
    cat > "$package/metadata.json" <<'EOF'
{
  "KPackageStructure": "KWin/Script",
  "KPlugin": { "Id": "sway-ask-lab", "Name": "Sway Ask Lab" },
  "X-Plasma-API": "javascript"
}
EOF
    cat > "$package/contents/code/main.js" <<'EOF'
registerShortcut("SwayAskLab", "Sway Ask Lab", "Meta+Shift+A", () => {
    callDBus("org.swayask.Lab", "/Lab", "org.swayask.Lab", "Open");
});
function report() {
    const window = workspace.windowList().find(w => w.resourceClass === "sway-ask");
    const area = workspace.activeScreen.geometry;
    const rect = window?.frameGeometry;
    callDBus("org.swayask.Lab", "/Lab", "org.swayask.Lab", "State", JSON.stringify({
        focused: !!window && workspace.activeWindow === window,
        rect: rect ? [rect.x, rect.y, rect.width, rect.height] : null,
        output: [area.x, area.y, area.width, area.height],
    }));
}
workspace.windowAdded.connect(window => {
    if (window.resourceClass !== "sway-ask") return;
    window.frameGeometryChanged.connect(report);
    report();
});
workspace.windowRemoved.connect(report);
workspace.windowActivated.connect(report);
EOF
    printf '[Plugins]\nsway-ask-labEnabled=true\n' > "$HOME/.config/kwinrc"
    export XDG_CURRENT_DESKTOP=KDE QT_FORCE_STDERR_LOGGING=1
    dbus-run-session -- kwin_wayland --wayland-display "$WAYLAND_DISPLAY" --socket lab-plasma \
      --width 1440 --height 900 \
      --exit-with-session "python3 /src/tests/desktops/plasma-probe.py" &
    wait "$!"
    ;;
esac
