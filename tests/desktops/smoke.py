import json
import os
from pathlib import Path
import subprocess
import sys
import time


desktop = sys.argv[1]
runtime = Path(os.environ["XDG_RUNTIME_DIR"])
home = Path.home()
endpoint = home / "endpoint"
launcher = home / ".local/bin/sway-ask"


def command(*args):
    return subprocess.check_output(args, text=True, timeout=5)


def wait_for(description, check):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        if result := check():
            return result
        time.sleep(0.05)
    raise AssertionError(f"Timed out waiting for {description}")


def rect(value):
    return [value[key] for key in ("x", "y", "width", "height")]


def panel_state():
    if desktop == "plasma":
        path = runtime / "panel.json"
        return json.loads(path.read_text()) if path.exists() else {}
    if desktop == "hyprland":
        windows = json.loads(command("hyprctl", "-j", "clients"))
        panels = [window for window in windows if window["class"] == "sway-ask"]
        if not panels:
            return {}
        panel, = panels
        output = next(out for out in json.loads(command("hyprctl", "-j", "monitors")) if out["focused"])
        active = json.loads(command("hyprctl", "-j", "activewindow"))
        return {"focused": panel["floating"] and active.get("address") == panel["address"],
                "rect": panel["at"] + panel["size"], "output": rect(output)}

    tree = json.loads(command("swaymsg", "-t", "get_tree"))
    pending = [tree]
    panels = []
    while pending:
        window = pending.pop()
        pending.extend(window["nodes"] + window["floating_nodes"])
        if window.get("app_id") == "sway-ask":
            panels.append(window)
    if not panels:
        return {}
    panel, = panels
    output = next(out for out in json.loads(command("swaymsg", "-t", "get_outputs")) if out["focused"])
    return {"focused": panel["focused"] and panel["type"] == "floating_con",
            "rect": rect(panel["rect"]), "output": rect(output["rect"])}


def placed():
    state = panel_state()
    if not state.get("focused"):
        return False
    x, y, width, height = state["rect"]
    ox, oy, ow, oh = state["output"]
    return (abs(x + width - ox - ow) <= 24
            and abs(width - min(520, ow)) <= 24
            and abs(height - min(oh, max(240, oh * 0.4))) <= 24
            and abs(y + height / 2 - oy - oh / 2) <= 24)


def keys(action):
    if desktop != "sway":
        command("lab-keys", action)
    elif action == "hotkey":
        command("wtype", "-M", "logo", "-M", "shift", "-k", "a")
    else:
        command("wtype", "-s", "150", "hello", "-k", "Return")


def hypr_instance():
    try:
        return next(iter(json.loads(command("hyprctl", "-j", "instances"))), None)
    except json.JSONDecodeError:
        return None


wait_for("chat stub", lambda: (home / ".config/sway-ask/config.toml").exists())
os.environ["SWAYSOCK"] = str(wait_for("parent Sway", lambda: next(runtime.glob("sway-ipc.*.sock"), None)))
if desktop == "plasma":
    os.environ["WAYLAND_DISPLAY"] = "lab-plasma"
    os.environ["XDG_CURRENT_DESKTOP"] = "KDE"
    bus = runtime / "bus"
    os.environ["DBUS_SESSION_BUS_ADDRESS"] = wait_for("KWin session bus", lambda: bus.exists() and bus.read_text())
elif desktop == "hyprland":
    instance = wait_for("Hyprland", hypr_instance)
    os.environ["XDG_CURRENT_DESKTOP"] = "Hyprland"
    os.environ["HYPRLAND_INSTANCE_SIGNATURE"] = instance["instance"]
    os.environ["WAYLAND_DISPLAY"] = instance["wl_socket"]
    wait_for("Hyprland output", lambda: json.loads(command("hyprctl", "-j", "monitors")))
else:
    os.environ["XDG_CURRENT_DESKTOP"] = "sway"
    os.environ["WAYLAND_DISPLAY"] = "wayland-1"
    wait_for("Sway output", lambda: json.loads(command("swaymsg", "-t", "get_outputs")))

try:
    print(f"{desktop}: direct launch", flush=True)
    subprocess.run([launcher], check=True, timeout=15, stdout=subprocess.DEVNULL)
    wait_for("focused panel at the right edge", placed)
    print(f"{desktop}: send a prompt", flush=True)
    for _ in range(10):
        keys("prompt")
        time.sleep(0.15)
        if len(lines := endpoint.read_text().splitlines()) > 1:
            break
    else:
        raise AssertionError("Chat stub received no prompt")
    path, request = json.loads(lines[1])
    assert path == "/v1/chat/completions" and request["messages"][-1]["content"] == "hello", request
    print(f"{desktop}: toggle closed and reopen using the hotkey", flush=True)
    keys("hotkey")
    wait_for("panel to close", lambda: not panel_state().get("rect"))
    keys("hotkey")
    wait_for("hotkey to reopen and focus the panel", placed)
    keys("hotkey")
    wait_for("reopened panel to close", lambda: not panel_state().get("rect"))
finally:
    print(f"Final {desktop} state: {panel_state()}", flush=True)
