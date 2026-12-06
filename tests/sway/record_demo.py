import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import shlex
import subprocess
import tempfile
import time
import tomllib

from tests.sway.test_panel import PanelTest, ROOT


def open_panel(panel):
    workspace = panel.windows("demo-workspace")[0]["rect"]
    panel.launch()
    panel.panel_on({"x": 0, "width": 1920, "height": 1080},
                   workspace["y"] + workspace["height"] / 2)


def quick_chat(panel, requests):
    time.sleep(1.2)
    open_panel(panel)
    question = "Undo my unpushed commit but keep it staged?"
    panel.run_command("wtype", "-s", "850", "-d", "45", question)
    panel.run_command("wtype", "-s", "1100", "-k", "Return")
    _, payload = requests.get(timeout=5)
    assert payload["messages"][-1] == {"role": "user", "content": question}
    assert payload["model"] == "qwen/qwen3-coder"
    time.sleep(5)
    panel.launch()
    panel.closed()


def reasoning(panel, requests):
    open_panel(panel)
    panel.run_command("wtype", "-s", "1500", "-d", "80", "/reasoning on", "-s", "1000", "-k", "Return")
    time.sleep(1.7)
    panel.run_command("wtype", "-d", "40", "My script works in foot but fails from a Sway keybind. Why?")
    panel.run_command("wtype", "-s", "1000", "-k", "Return")
    _, payload = requests.get(timeout=5)
    assert payload["model"] == "qwen/qwen3.5-397b-a17b"
    assert payload["reasoning"] == {"enabled": True}


def profiles(panel, requests):
    open_panel(panel)
    panel.run_command("wtype", "-s", "1500", "-d", "85", "/connect", "-s", "750", "-k", "Return")
    panel.run_command("wtype", "-s", "2300", "-d", "150", "Local")
    panel.run_command("wtype", "-s", "1900", "-k", "Return")
    time.sleep(1.8)
    panel.run_command("wtype", "-d", "40", "How do I send a window to workspace 3 without following it?")
    panel.run_command("wtype", "-s", "1000", "-k", "Return")
    _, payload = requests.get(timeout=5)
    assert payload["model"] == "qwen3:8b"


def record(panel, requests, scene, destination):
    fps = 18
    if scene is quick_chat:
        capture = ["-o", "HEADLESS-1"]
        framing = "scale=1440:-2:flags=lanczos,"
    else:
        capture = ["-g", "1110,195 810x700"]
        framing = ""
    filters = (f"{framing}setpts=PTS/1.30,fps={fps},"
               "split[a][b];[a]palettegen[p];[b][p]paletteuse=dither=none")
    with tempfile.TemporaryDirectory(prefix="sway-ask-demo-") as directory:
        frames = Path(directory)
        with ThreadPoolExecutor(max_workers=1) as executor:
            action = executor.submit(scene, panel, requests)
            deadline = time.monotonic()
            index = 0
            tail = fps * (2 if scene is quick_chat else 6)
            while tail:
                if action.done():
                    tail -= 1
                panel.run_command("grim", "-l", "1", *capture, frames / f"{index:04d}.png")
                index += 1
                deadline += 1 / fps
                time.sleep(max(0, deadline - time.monotonic()))
            action.result()
        subprocess.run(
            ["ffmpeg", "-hide_banner", "-loglevel", "error", "-filter_complex_threads", "1",
             "-framerate", str(fps), "-i", str(frames / "%04d.png"), "-filter_complex",
             filters,
             "-y", str(destination)],
            check=True,
        )


def rice_desktop(panel, directory, scene):
    wallpaper = Path(__file__).with_name("demo-wallpaper.svg").resolve()
    panel.ipc(f"output HEADLESS-1 bg {shlex.quote(str(wallpaper))} fill")
    panel.ipc("client.focused #f5c2e7 #1e1e2e #f5e0dc #f5c2e7 #f5c2e7")
    panel.ipc("client.unfocused #6c7086 #1e1e2e #cdd6f4 #6c7086 #6c7086")
    config = directory / "waybar.json"
    config.write_text(json.dumps({
        "layer": "top", "position": "top", "height": 42,
        "margin-top": 18, "margin-left": 36, "margin-right": 36,
        "modules-left": ["custom/host", "sway/workspaces"],
        "modules-center": ["custom/session"],
        "modules-right": ["custom/output", "clock"],
        "sway/workspaces": {"persistent-workspaces": {"1": [], "2": [], "3": [], "4": []}},
        "custom/host": {"format": "◆  nightshift"},
        "custom/session": {"format": "✦  FIELD NOTES"},
        "custom/output": {"format": "SWAY  /  WAYLAND"},
        "clock": {"format": "{:%H:%M}"},
    }))
    style = directory / "waybar.css"
    style.write_text("""
        * { font-family: monospace; font-size: 15px; }
        window#waybar { background: transparent; color: #cdd6f4; }
        #custom-host, #custom-session, #custom-output, #clock, #workspaces {
            background: #1e1e2e; border: 1px solid #6c7086; border-radius: 20px;
            margin: 0 5px; padding: 0 18px;
        }
        #custom-host { color: #cba6f7; }
        #custom-session { color: #f5c2e7; }
        #custom-output { color: #94e2d5; }
        #workspaces { padding: 0 5px; }
        #workspaces button { color: #bac2de; padding: 0 12px; }
        #workspaces button.focused { background: #cba6f7; color: #1e1e2e; border-radius: 18px; }
    """)
    panel.ipc(f"exec waybar -c {shlex.quote(str(config))} -s {shlex.quote(str(style))}")
    terminal_text = {
        quick_chat: "git log -2 --oneline\n"
                    "  \x1b[93m9f13c2a\x1b[0m WIP: save debug logs\n"
                    "  \x1b[93m7de4a19\x1b[0m Document Sway shortcuts",
        reasoning: "grep bindsym ~/.config/sway/config\n"
                   "  bindsym $mod+n exec ~/bin/notes",
        profiles: "swaymsg -t get_workspaces --raw | jq -r '.[].name'\n"
                  "  1",
    }
    work = directory / "workspace.txt"
    work.write_text(
        "\n  \x1b[95m◆  ~/projects/field-notes\x1b[0m\n"
        "  ──────────────────────────────────────\n\n"
        f"  \x1b[96m❯\x1b[0m {terminal_text[scene]}\n\n"
        "  \x1b[96m❯\x1b[0m \n"
    )
    panel.ipc(f"exec foot --app-id=demo-workspace tail -n +1 -f {shlex.quote(str(work))}")
    panel.wait_for("visible workspace", lambda: panel.windows("demo-workspace"))
    panel.ipc("[app_id=demo-workspace] floating enable, border pixel 2, "
              "resize set 830 520, move absolute position 100 280")


def main():
    panel = PanelTest()
    demos = (
        (quick_chat, "sway-desktop", "git reset --soft HEAD~1\n\n"
         "Your changes stay staged.\n"
         "Review them with git diff --cached."),
        (reasoning, "reasoning-mode", "Sway may run with a different PATH.\n\n"
         "Use an absolute path in your keybind.\n"
         "If it still fails, capture stderr."),
        (profiles, "profile-switching", "swaymsg move container to workspace 3\n\n"
         "Moves the window without switching workspaces."),
    )
    for scene, filename, reply in demos:
        with panel.session(reply) as requests:
            legacy = Path(panel.env["XDG_CONFIG_HOME"]) / "sway-ask/config.toml"
            base_url = tomllib.loads(legacy.read_text())["base_url"]
            active = "Work"
            saved = {active: {"base_url": base_url, "provider": "OpenRouter", "model": "qwen/qwen3-coder"}}
            if scene is reasoning:
                active = "Research"
                saved = {active: {"base_url": base_url, "provider": "OpenRouter",
                                  "model": "qwen/qwen3.5-397b-a17b", "reasoning_control": "reasoning"}}
            elif scene is profiles:
                saved["Local"] = {"base_url": base_url, "provider": "Ollama", "model": "qwen3:8b"}
            legacy.with_name("profiles.json").write_text(json.dumps({"active": active, "profiles": saved}))
            foot = legacy.parent.parent / "foot"
            foot.mkdir()
            (foot / "foot.ini").write_text(
                "font=monospace:size=12\npad=14x12\n[colors]\n"
                "background=1e1e2e\nforeground=cdd6f4\n"
                "bright3=f9e2af\nbright5=cba6f7\nbright6=94e2d5\n"
            )
            rice_desktop(panel, foot, scene)
            time.sleep(0.3)
            record(panel, requests, scene, ROOT / "docs" / f"{filename}.gif")


if __name__ == "__main__":
    main()
