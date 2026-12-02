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
    time.sleep(0.7)
    panel.open_primary()
    question = "How do I see Git's last 5 commits on one line each?"
    panel.run_command("wtype", "-s", "300", "-d", "30", question, "-s", "300", "-k", "Return")
    _, payload = requests.get(timeout=5)
    assert payload["messages"][-1] == {"role": "user", "content": question}
    time.sleep(2.6)
    panel.launch()
    panel.closed()


def reasoning(panel, requests):
    panel.open_primary()
    panel.type_line("/reasoning on")
    panel.type_line("Why do leaves change color?")
    _, payload = requests.get(timeout=5)
    assert payload["chat_template_kwargs"] == {"enable_thinking": True}
    time.sleep(1.7)
    panel.type_line("/model")
    time.sleep(1.6)
    panel.type_line("2")
    time.sleep(1.8)
    panel.type_line("Why do leaves change color?")
    _, payload = requests.get(timeout=5)
    assert payload["model"] == "quick-model" and len(payload["messages"]) == 1


def profiles(panel, requests):
    panel.open_primary()
    panel.type_line("/connect")
    panel.run_command("wtype", "-s", "1300", "-d", "80", "Off", "-s", "850", "-k", "Return")
    time.sleep(1.5)
    panel.type_line("Which profile is this?")
    _, payload = requests.get(timeout=5)
    assert payload["model"] == "offline-model"


def record(panel, requests, scene, destination):
    fps = 24 if scene is quick_chat else 12
    region = "840,284 1080x512" if scene is quick_chat else "1200,300 720x480"
    with tempfile.TemporaryDirectory(prefix="sway-ask-demo-") as directory:
        frames = Path(directory)
        with ThreadPoolExecutor(max_workers=1) as executor:
            action = executor.submit(scene, panel, requests)
            deadline = time.monotonic()
            index = 0
            tail = fps
            while tail:
                if not action.done():
                    tail = fps if scene is quick_chat else fps * 2
                else:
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
        (quick_chat, "demo", "git log -5 --oneline\n\nShows the five latest commits, one per line."),
        (reasoning, "reasoning", "As chlorophyll breaks down, other leaf pigments become visible."),
        (profiles, "profiles", "This is the Offline demo profile."),
    )
    for scene, filename, reply in demos:
        with panel.session(reply, models=("demo-reasoner", "quick-model")) as requests:
            legacy = Path(panel.env["XDG_CONFIG_HOME"]) / "sway-ask/config.toml"
            base_url = tomllib.loads(legacy.read_text())["base_url"]
            primary = {"base_url": base_url, "provider": "Local demo", "model": "quick-model"}
            saved = {"Everyday": primary}
            if scene is reasoning:
                primary.update(model="demo-reasoner", reasoning_control="chat_template_kwargs")
            elif scene is profiles:
                saved["Offline"] = {**primary, "model": "offline-model"}
            legacy.with_name("profiles.json").write_text(json.dumps({
                "active": "Everyday", "profiles": saved,
            }))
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
                    "  $ git status --short\n"
                    "   M README.md\n"
                    "   M notes/wayland.md\n\n"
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
