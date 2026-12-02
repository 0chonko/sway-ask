import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import shlex
import subprocess
import tempfile
import time
import tomllib

from tests.sway.test_panel import PanelTest, ROOT


def quick_chat(panel, requests):
    time.sleep(1.2)
    panel.open_primary()
    question = "Undo my last unpushed commit but keep changes staged?"
    panel.run_command("wtype", "-s", "850", "-d", "45", question)
    panel.run_command("wtype", "-s", "1100", "-k", "Return")
    _, payload = requests.get(timeout=5)
    assert payload["messages"][-1] == {"role": "user", "content": question}
    assert payload["model"] == "qwen/qwen3-coder"
    time.sleep(5)
    panel.launch()
    panel.closed()


def reasoning(panel, requests):
    panel.open_primary()
    panel.run_command("wtype", "-s", "1500", "-d", "80", "/reasoning on", "-s", "1000", "-k", "Return")
    time.sleep(1.7)
    panel.run_command("wtype", "-d", "40", "My script works in foot but fails from a Sway keybind. Why?")
    panel.run_command("wtype", "-s", "1000", "-k", "Return")
    _, payload = requests.get(timeout=5)
    assert payload["model"] == "qwen/qwen3.5-397b-a17b"
    assert payload["reasoning"] == {"enabled": True}


def profiles(panel, requests):
    panel.open_primary()
    panel.run_command("wtype", "-s", "1500", "-d", "85", "/connect", "-s", "750", "-k", "Return")
    panel.run_command("wtype", "-s", "2300", "-d", "150", "Local")
    panel.run_command("wtype", "-s", "1900", "-k", "Return")
    time.sleep(1.8)
    panel.run_command("wtype", "-d", "40", "How do I send a window to workspace 3 without following it?")
    panel.run_command("wtype", "-s", "1000", "-k", "Return")
    _, payload = requests.get(timeout=5)
    assert payload["model"] == "qwen3:8b"


def record(panel, requests, scene, destination):
    fps = 24 if scene is quick_chat else 12
    region = "840,284 1080x512" if scene is quick_chat else "1200,300 720x480"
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
                panel.run_command("grim", "-l", "1", "-g", region, frames / f"{index:04d}.png")
                index += 1
                deadline += 1 / fps
                time.sleep(max(0, deadline - time.monotonic()))
            action.result()
        subprocess.run(
            ["ffmpeg", "-hide_banner", "-loglevel", "error", "-filter_complex_threads", "1",
             "-framerate", str(fps), "-i", str(frames / "%04d.png"), "-filter_complex",
             "split[a][b];[a]palettegen[p];[b][p]paletteuse=dither=none",
             "-y", str(destination)],
            check=True,
        )


def main():
    panel = PanelTest()
    demos = (
        (quick_chat, "demo", "git reset --soft HEAD~1\n\n"
         "Drops the last commit and keeps its changes staged.\n"
         "Run git diff --cached to review them before recommitting."),
        (reasoning, "reasoning", "A Sway keybind doesn't load your interactive shell config.\n"
         "It may have a different PATH or working directory.\n\n"
         "Use an absolute script path in bindsym. If it still fails,\n"
         "redirect stderr to a file to see the actual error."),
        (profiles, "profiles", "swaymsg move container to workspace number 3\n\n"
         "Moves the focused window and leaves you on your current workspace."),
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
                "font=monospace:size=10\npad=9x7\n[colors-dark]\nbackground=171f24\nforeground=e3e9ec\n"
            )
            assert panel.ipc("output HEADLESS-1 bg #2b383e solid_color") == [{"success": True}]
            if scene is quick_chat:
                work = foot / "workspace.txt"
                work.write_text(
                    "\n  ~/projects/field-notes\n"
                    "  ────────────────────────────\n\n"
                    "  $ git log -2 --oneline\n"
                    "  9f13c2a WIP: save debug logs\n"
                    "  7de4a19 Document Sway shortcuts\n\n"
                    "  $ \n"
                )
                panel.ipc(f"exec foot --app-id=demo-workspace tail -n +1 -f {shlex.quote(str(work))}")
                panel.wait_for("visible workspace", lambda: panel.windows("demo-workspace"))
                panel.ipc("[app_id=demo-workspace] floating enable, border pixel 2, "
                          "resize set 760 464, move absolute position 864 308")
            time.sleep(0.3)
            record(panel, requests, scene, ROOT / "docs" / f"{filename}.gif")


if __name__ == "__main__":
    main()
