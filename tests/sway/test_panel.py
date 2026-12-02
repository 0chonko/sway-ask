from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import site
import subprocess
import tempfile
import time
import unittest

from tests.chat_stub import chat_stub

ROOT = Path(__file__).resolve().parents[2]
REPLY = "Local UI test reply"


class PanelTest(unittest.TestCase):
    def run_command(self, *args, input=None):
        return subprocess.run(
            args, env=self.env, input=input, capture_output=True, text=True, timeout=5, check=True,
        ).stdout

    def ipc(self, *args, query="command"):
        return json.loads(self.run_command("swaymsg", "-r", "-t", query, "--", *args))

    def wait_for(self, description, ready):
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if result := ready():
                return result
            time.sleep(0.05)
        self.fail(f"Timed out waiting for {description}")

    def windows(self, app_id):
        return json.loads(self.run_command(
            "jq", "--arg", "app_id", app_id, "[.. | objects | select(.app_id == $app_id)]",
            input=self.run_command("swaymsg", "-r", "-t", "get_tree"),
        ))

    def panel_on(self, output, center_y):
        windows = []

        def placed():
            nonlocal windows
            windows = self.windows("sway-ask")
            if len(windows) != 1 or not windows[0]["focused"]:
                return
            window = windows[0]
            rect = window["rect"]
            if (window["type"] != "floating_con"
                    or abs(rect["x"] + rect["width"] - output["x"] - output["width"]) > 24
                    or abs(rect["width"] - min(520, output["width"])) > 24
                    or abs(rect["height"] - min(output["height"], max(240, output["height"] * 0.4))) > 24
                    or abs(rect["y"] + rect["height"] / 2 - center_y) > 24):
                return
            return window

        try:
            self.wait_for(f"one focused floating panel near ({output['x'] + output['width']},"
                          f" {center_y})", placed)
        except AssertionError as error:
            raise AssertionError(f"{error}; detected windows: {windows}") from None

    def launch(self):
        self.run_command("wtype", "-M", "logo", "-M", "shift", "-k", "a")

    def stop(self, sway):
        if sway.poll() is None:
            sway.terminate()
            try:
                sway.wait(timeout=5)
            except subprocess.TimeoutExpired:
                sway.kill()
                sway.wait(timeout=5)

    @contextmanager
    def session(self, reply=REPLY, *, models=(), pause_placement=False):
        with tempfile.TemporaryDirectory(prefix="sway-ask-ui-") as directory, \
                chat_stub(reply, models=models) as (port, requests):
            home = Path(directory)
            runtime = home / "run"
            runtime.mkdir(mode=0o700)
            self.env = {**os.environ, "HOME": str(home), "XDG_RUNTIME_DIR": str(runtime),
                        "XDG_CONFIG_HOME": str(home / "config"), "WLR_BACKENDS": "headless",
                        "WLR_HEADLESS_OUTPUTS": "1", "WLR_RENDERER": "pixman",
                        "WLR_LIBINPUT_NO_DEVICES": "1", "SWAY_ASK_API_KEY": "",
                        "no_proxy": "127.0.0.1"}
            if site.ENABLE_USER_SITE:
                # Isolate application config without hiding user-installed dependencies.
                self.env["PYTHONUSERBASE"] = site.getuserbase()
            for key in ("SWAYSOCK", "WAYLAND_DISPLAY", "WAYLAND_SOCKET", "DISPLAY",
                        "FOOT_CONFIG"):
                self.env.pop(key, None)
            self.env["XDG_CACHE_HOME"] = str(home / "cache")
            if pause_placement:
                swaymsg = home / "swaymsg"
                swaymsg.write_text(
                    '#!/bin/sh\n'
                    'case "$*" in *"resize set"*)\n'
                    '  touch "$XDG_RUNTIME_DIR/placing"\n'
                    '  while [ ! -e "$XDG_RUNTIME_DIR/place" ]; do sleep 0.02; done;;\n'
                    'esac\n'
                    'exec "$REAL_SWAYMSG" "$@"\n'
                )
                swaymsg.chmod(0o755)
                self.env["REAL_SWAYMSG"] = shutil.which("swaymsg")
                self.env["PATH"] = f"{home}:{self.env['PATH']}"
            with self.compositor(home, runtime, port):
                try:
                    yield requests
                finally:
                    if pause_placement:
                        (runtime / "place").touch()

    @contextmanager
    def compositor(self, home, runtime, port):
        printed = self.run_command("bash", ROOT / "install.sh")
        rules = [line for line in printed.splitlines()
                 if line.startswith(("for_window ", "bindsym "))]
        self.assertEqual(len(rules), 2)
        self.assertIn("\n".join(rules), (ROOT / "README.md").read_text())
        (home / "config/sway-ask/config.toml").write_text(
            f'base_url = "http://127.0.0.1:{port}/v1"\n'
            'model = "ui-test"\nsystem_prompt = "Be brief."\n'
        )
        config = home / "sway.conf"
        config.write_text(
            "set $mod Mod4\nxwayland disable\n"
            "output HEADLESS-1 resolution 1920x1080 position 0 0\n"
            + "\n".join(rules) + "\n"
        )
        log_path = home / "sway.log"
        with log_path.open("w") as log:
            sway = None
            try:
                subprocess.run(["sway", "-C", "-c", config], env=self.env,
                               stdout=log, stderr=log, check=True, timeout=5)
                sway = subprocess.Popen(["sway", "-d", "-c", config], env=self.env,
                                        stdout=log, stderr=log)
                for key, pattern in (("SWAYSOCK", "sway-ipc.*.sock"),
                                     ("WAYLAND_DISPLAY", "wayland-*")):
                    self.env[key] = str(self.wait_for(
                        key, lambda: next((p for p in runtime.glob(pattern) if p.is_socket()), None)
                    ))
                self.wait_for("focused 1920x1080 output", lambda: any(
                    o["focused"] and o["rect"]["width"] == 1920 and o["rect"]["height"] == 1080
                    for o in self.ipc(query="get_outputs")
                ))
                yield
            except Exception:
                artifacts = Path(os.environ.get("SWAY_TEST_ARTIFACTS", "sway-test-artifacts")) / self.id()
                artifacts.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(log_path, artifacts / "sway.log")
                if "WAYLAND_DISPLAY" in self.env:
                    try:
                        self.run_command("grim", artifacts / "failure.png")
                    except (subprocess.SubprocessError, OSError) as error:
                        print(f"Could not capture screenshot: {error}", flush=True)
                print(f"Sway diagnostics: {artifacts.resolve()}", flush=True)
                raise
            finally:
                if sway is not None:
                    self.stop(sway)

    def open_primary(self):
        self.launch()
        self.panel_on({"x": 0, "width": 1920, "height": 1080}, 540)

    def closed(self):
        self.wait_for("panel to close", lambda: not self.windows("sway-ask"))

    def test_panel_is_hidden_before_placement(self):
        with self.session(pause_placement=True):
            runtime = Path(self.env["XDG_RUNTIME_DIR"])
            before, during, after = (runtime / f"{frame}.png" for frame in ("before", "during", "after"))
            self.run_command("grim", before)
            self.launch()
            self.wait_for("launcher to reach placement", (runtime / "placing").exists)
            self.run_command("grim", during)
            self.assertTrue(before.read_bytes() == during.read_bytes(), "Unpositioned panel is visible")
            (runtime / "place").touch()
            self.panel_on({"x": 0, "width": 1920, "height": 1080}, 540)
            self.run_command("grim", after)
            self.assertTrue(before.read_bytes() != after.read_bytes(), "Positioned panel is still hidden")

    def test_hotkey_can_close_panel_while_opening(self):
        with self.session(pause_placement=True):
            runtime = Path(self.env["XDG_RUNTIME_DIR"])
            self.launch()
            self.wait_for("launcher to reach placement", (runtime / "placing").exists)
            self.launch()
            (runtime / "place").touch()
            self.closed()
            self.open_primary()

    def test_hotkey_and_session_reset(self):
        with self.session() as requests:
            self.open_primary()
            self.type_line("/system-prompt Use bullets.")
            self.type_line("Hello")
            system = {"role": "system", "content": "Use bullets."}
            user = {"role": "user", "content": "Hello"}
            self.assert_request(requests, [system, user])
            self.type_line("Follow-up")
            self.assert_request(requests, [system, user, {"role": "assistant", "content": REPLY},
                                           {"role": "user", "content": "Follow-up"}])
            self.launch()
            self.closed()
            self.open_primary()
            self.type_line("Fresh")
            self.assert_request(requests, [system, {"role": "user", "content": "Fresh"}])

    def type_line(self, text):
        self.run_command("wtype", "-s", "200", "-d", "15", text, "-k", "Return")

    def test_slash_dropdown(self):
        with self.session() as requests:
            self.open_primary()
            self.run_command("wtype", "-s", "200", "/sys", "-s", "200", "-k", "Return",
                             "-s", "200", " Use bullets.", "-k", "Return")
            self.type_line("Hello")
            self.assert_request(requests, [{"role": "system", "content": "Be brief. Use bullets."},
                                           {"role": "user", "content": "Hello"}])

    def test_reasoning_toggle(self):
        reasoning_model = "deepseek-v4.1-flash-1017"
        with self.session() as requests:
            config = Path(self.env["XDG_CONFIG_HOME"]) / "sway-ask/config.toml"
            config.write_text(config.read_text().replace('model = "ui-test"', f'model = "{reasoning_model}"')
                              + 'reasoning_control = "chat_template_kwargs"\n')
            self.open_primary()
            for enabled in (True, False):
                self.type_line(f"/reasoning {'on' if enabled else 'off'}")
                self.type_line("Hello")
                endpoint, payload = requests.get(timeout=5)
                self.assertEqual(endpoint, "/v1/chat/completions")
                self.assertEqual(payload["model"], reasoning_model)
                self.assertEqual(payload["chat_template_kwargs"], {"enable_thinking": enabled})
                self.assertEqual(payload["messages"][-1], {"role": "user", "content": "Hello"})
            for model in ("llama3.1:8b", reasoning_model):
                self.type_line(f"/model {model}")
                if model == reasoning_model:
                    self.type_line("Before toggling")
                    _, payload = requests.get(timeout=5)
                    self.assertEqual(payload.get("chat_template_kwargs"), {"enable_thinking": False})
                self.type_line("/reasoning on")
                self.type_line("After switching")
                _, payload = requests.get(timeout=5)
                self.assertEqual(payload["model"], model)
                if model == reasoning_model:
                    self.assertEqual(payload.get("chat_template_kwargs"), {"enable_thinking": True})
                else:
                    self.assertNotIn("chat_template_kwargs", payload)

    def assert_request(self, requests, messages):
        self.assertEqual(requests.get(timeout=5),
                         ("/v1/chat/completions", {"model": "ui-test", "messages": messages}))

    def test_exit_keys(self):
        with self.session() as requests:
            for keys in (("-k", "Return"), ("-M", "ctrl", "-k", "d"), ("-M", "ctrl", "-k", "c")):
                with self.subTest(keys=keys):
                    self.open_primary()
                    self.run_command("wtype", "-s", "200", *keys)
                    self.closed()
                    self.assertTrue(requests.empty())

    def test_secondary_output_placement(self):
        with self.session():
            self.check_secondary_output()

    def test_scaled_output_placement_near_floating_window(self):
        for scale in (1.25, 1.5, 2):
            with self.subTest(scale=scale), self.session():
                self.check_secondary_output(scale=scale, floating=True)
                self.launch()
                self.closed()

    def check_secondary_output(self, scale=1, floating=False):
        for command in ("create_output", f"output HEADLESS-2 resolution 1280x1024 scale {scale} position -1280 0",
                        "focus output HEADLESS-2", "exec foot --app-id=sway-test-anchor sleep 60"):
            self.assertEqual(self.ipc(command), [{"success": True}])
        self.wait_for("anchor window", lambda: self.windows("sway-test-anchor"))
        self.assertEqual(self.ipc("splitv"), [{"success": True}])
        self.assertEqual(self.ipc("exec foot --app-id=sway-test-neighbor sleep 60"),
                         [{"success": True}])
        self.wait_for("neighbor window", lambda: self.windows("sway-test-neighbor"))
        self.assertEqual(self.ipc("[app_id=sway-test-anchor] focus"), [{"success": True}])
        if floating:
            self.assertEqual(self.ipc("floating enable"), [{"success": True}])
            self.wait_for("floating anchor", lambda: self.windows("sway-test-anchor")[0]["type"]
                          == "floating_con")
            self.assertEqual(self.ipc("resize set 200 200"), [{"success": True}])
            self.wait_for("resized anchor", lambda: abs(
                self.windows("sway-test-anchor")[0]["rect"]["width"] - 200) <= 12)
            self.assertEqual(self.ipc("move absolute position -1260 20"), [{"success": True}])
            self.wait_for("moved anchor", lambda: self.windows("sway-test-anchor")[0]["rect"]["x"]
                          == -1260)
        anchor = self.windows("sway-test-anchor")[0]["rect"]
        output = next(o["rect"] for o in self.ipc(query="get_outputs") if o["name"] == "HEADLESS-2")
        self.assertLess(anchor["height"], output["height"])
        panel_height = max(240, output["height"] * 0.4)
        center = max(output["y"] + panel_height / 2, anchor["y"] + anchor["height"] / 2)
        self.launch()
        self.panel_on(output, center)
