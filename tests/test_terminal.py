from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import pty
import select
import struct
import subprocess
import sys
import tempfile
import termios
import time
import unittest

from tests.chat_stub import chat_stub


ROOT = Path(__file__).resolve().parents[1]


class TerminalTest(unittest.TestCase):
    @contextmanager
    def terminal(self, port, reasoning=None, *, malformed=False, model="test"):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            (home / "sway-ask").mkdir()
            config = f'base_url = "http://127.0.0.1:{port}/v1"\nmodel = "{model}"\nprovider = "Stub"\n'
            if reasoning:
                config += f'reasoning_control = "{reasoning}"\n'
            if port is not None:
                (home / "sway-ask/config.toml").write_text(config)
            if malformed:
                (home / "sway-ask/config.toml").write_text("broken = [")
            master, slave = pty.openpty()
            fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 80, 0, 0))
            try:
                env = {**os.environ, "XDG_CONFIG_HOME": directory, "PROMPT_TOOLKIT_NO_CPR": "0",
                       "TERM": "xterm", "PATH": directory, "SWAY_ASK_API_KEY": "",
                       "no_proxy": "127.0.0.1"}
                args = ["--setup"] if malformed else []
                process = subprocess.Popen([sys.executable, ROOT / "bin/sway-ask-chat", *args],
                                           stdin=slave, stdout=slave, stderr=slave, env=env)
                self.tty, self.pending = master, b""
                try:
                    if port is not None:
                        self.expect(f"Stub / {model}")
                        self.expect("Ask ›")
                        self.expect("Ctrl+D Close")
                    yield home / "sway-ask"
                finally:
                    process.kill()
                    process.wait(timeout=5)
            finally:
                os.close(master)
                os.close(slave)

    def expect(self, text):
        token = text.encode()
        deadline = time.monotonic() + 5
        while token not in self.pending:
            if not select.select([self.tty], [], [], max(0, deadline - time.monotonic()))[0]:
                self.fail(f"Expected {text!r}, got {self.pending!r}")
            self.pending += os.read(self.tty, 4096)
            if b"\x1b[6n" in self.pending:
                self.pending = self.pending.replace(b"\x1b[6n", b"")
                # The PTY has no terminal emulator to report the cursor position.
                os.write(self.tty, b"\x1b[20;1R")
        self.pending = self.pending.split(token, 1)[1]

    def enter(self, keys, output):
        os.write(self.tty, keys + b"\n")
        self.expect(output)
        self.expect("Ask ›")

    def test_first_launch_setup(self):
        for malformed in (False, True):
            with self.subTest(malformed=malformed), self.terminal(None, malformed=malformed) as directory:
                if malformed:
                    self.expect("Invalid config.toml")
                self.expect("https://api.openai.com/v1")
                os.write(self.tty, b"\n")
                self.expect("Base URL")
                os.write(self.tty, b"\n")
                self.expect("Model ID")
                os.write(self.tty, b"example-model\n")
                self.expect("API key")
                os.write(self.tty, b"test-secret")
                self.expect("› ********")
                os.write(self.tty, b"\n")
                self.expect("Reasoning control")
                os.write(self.tty, b"reasoning_effort\n")
                self.expect("OpenAI / example-model")
                path = directory / "profiles.json"
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
                self.assertEqual(json.loads(path.read_text())["profiles"]["OpenAI"]["api_key"],
                                 "test-secret")
                self.assertEqual(json.loads(path.read_text())["profiles"]["OpenAI"]["reasoning_control"],
                                 "reasoning_effort")
                if malformed:
                    self.assertEqual((directory / "config.toml").read_text(), "broken = [")

    def open_connect(self):
        os.write(self.tty, b"/con")
        self.expect("Set up or switch providers")
        os.write(self.tty, b"\n")
        self.expect("Profile ›")
        os.write(self.tty, b"--add\n")
        self.expect("https://api.openai.com/v1")
        self.expect("\x1b[?25h")

    def test_connect_starts_fresh_chat(self):
        with chat_stub("Visible reply") as (port, requests), self.terminal(port):
            self.enter(b"Before", "Visible reply")
            requests.get_nowait()
            self.open_connect()
            os.write(self.tty, b"custom")
            self.expect("\x1b[?25h")
            os.write(self.tty, b"\n")
            self.expect("Base URL")
            os.write(self.tty, f"http://127.0.0.1:{port}/v1\n".encode())
            self.expect("Model ID")
            os.write(self.tty, b"new-model\n")
            self.expect("API key")
            os.write(self.tty, b"\n")
            self.expect("Reasoning control")
            self.enter(b"", "Connected to Custom / new-model")
            self.enter(b"After", "Visible reply")
            self.assertEqual(requests.get_nowait()[1]["messages"],
                             [{"role": "user", "content": "After"}])
            self.enter(b"/connect Stub", "Connected to Stub / test")
            self.enter(b"Back", "Visible reply")
            self.assertEqual(requests.get_nowait()[1]["messages"],
                             [{"role": "user", "content": "Back"}])
            os.write(self.tty, b"/connect\n")
            self.expect("Profile ›")
            self.expect("Switch profile")
            self.expect("\x1b[?25h")
            self.enter(b"\x1b[B\x1b[B", "Connected to Custom / new-model")
            self.enter(b"Again", "Visible reply")
            self.assertEqual(requests.get_nowait()[1], {
                "model": "new-model", "messages": [{"role": "user", "content": "Again"}],
            })

    def test_model_selection_persists_and_resets_history(self):
        for models, selection in ((("new-model", "test"), b"1"), ((), b"new-model")):
            with self.subTest(models=models), chat_stub("Visible reply", models=models) as (port, requests), \
                    self.terminal(port, "reasoning_effort") as directory:
                self.enter(b"/reasoning on", "Reasoning: on")
                self.enter(b"Before", "Visible reply")
                self.assertEqual(requests.get_nowait()[1]["reasoning_effort"], "low")
                os.write(self.tty, b"/model\n")
                self.expect("1. new-model" if models else "No model list available")
                self.expect("Model number or ID")
                self.enter(selection, "Connected to Stub / new-model")
                self.enter(b"/reasoning on", "Reasoning control is not configured")
                self.enter(b"After", "Visible reply")
                self.assertEqual(requests.get_nowait()[1], {
                    "model": "new-model", "messages": [{"role": "user", "content": "After"}],
                })
                store = json.loads((directory / "profiles.json").read_text())
                self.assertEqual(store["profiles"][store["active"]]["model"], "new-model")
                self.assertIsNone(store["profiles"][store["active"]].get("reasoning_control"))

    def test_connect_cancel_keeps_chat_and_config(self):
        with chat_stub("Visible reply") as (port, requests), self.terminal(port) as directory:
            config = (directory / "config.toml").read_text()
            self.enter(b"Before", "Visible reply")
            requests.get_nowait()
            self.open_connect()
            os.write(self.tty, b"\n")
            self.expect("Base URL")
            os.write(self.tty, b"\x03")
            self.expect("Setup cancelled.")
            self.expect("Ask ›")
            self.assertEqual((directory / "config.toml").read_text(), config)
            self.enter(b"After", "Visible reply")
            self.assertEqual(requests.get_nowait()[1]["messages"], [
                {"role": "user", "content": "Before"},
                {"role": "assistant", "content": "Visible reply"},
                {"role": "user", "content": "After"},
            ])

    def test_turn_layout(self):
        with chat_stub("Visible reply") as (port, _), self.terminal(port):
            for message in ("First question", "Follow-up"):
                os.write(self.tty, message.encode() + b"\n")
                self.expect("─" * 72)
                self.expect("You")
                self.expect(message)
                self.expect("Assistant")
                self.expect("Waiting for reply…")
                self.expect("\r\x1b[K")
                self.expect("Visible reply")
                self.expect("Ask ›")
                self.expect("Ctrl+D Close")

    def test_commands_completion_and_recall(self):
        with chat_stub("Visible reply") as (port, requests), self.terminal(port) as directory:
            os.write(self.tty, b"/")
            self.expect("View or change reply instructions")
            self.expect("Toggle reasoning for this chat")
            self.expect("List or change models")
            self.enter(b"\x1b[A\x1b[A", "Reasoning control is not configured")
            os.write(self.tty, b"/sys")
            self.expect("View or change reply instructions")
            os.write(self.tty, b"\n")
            self.expect("System prompt ›")
            self.enter(b"Be brief.", "System prompt: Be brief.")
            os.write(self.tty, b"/system-prompt\n")
            self.expect("System prompt ›")
            self.expect("Be brief.")
            self.enter(b" Use bullets.", "System prompt: Be brief. Use bullets.")
            self.enter(b"/system-prompt --clear", "System prompt: (none)")
            self.assertEqual(json.loads((directory / "profiles.json").read_text())
                             ["profiles"]["Stub"]["system_prompt"], "")
            os.write(self.tty, b"/rea")
            self.expect("Toggle reasoning for this chat")
            self.expect("\x1b[?25h")
            os.write(self.tty, b"\x1b")
            self.expect("\x1b[?25h")
            self.enter(b"", "Unknown command")
            self.enter(b"/unknown", "Unknown command")
            self.assertTrue(requests.empty())
            self.enter(b"First", "Visible reply")
            self.enter(b"\x1b[A\x1b[BSecond", "Visible reply")
            self.assertEqual(requests.get_nowait()[1]["messages"], [
                {"role": "user", "content": "First"},
            ])
            self.assertEqual(requests.get_nowait()[1]["messages"][-1],
                             {"role": "user", "content": "Second"})

    def test_reasoning_controls(self):
        for mode, on, off in (
            ("reasoning_effort", "low", "none"),
            ("chat_template_kwargs", {"enable_thinking": True}, {"enable_thinking": False}),
        ):
            with self.subTest(mode=mode), chat_stub("Visible reply") as (port, requests), \
                    self.terminal(port, mode):
                for command, output, value in (
                    (b"/reasoning invalid", "Usage:", off),
                    (b"/rea\t", "Reasoning: on", on),
                    (b"/reasoning off", "Reasoning: off", off),
                    (b"/reasoning on", "Reasoning: on", on),
                ):
                    self.enter(command, output)
                    self.assertTrue(requests.empty())
                    self.enter(b"Hello", "Visible reply")
                    self.assertEqual(requests.get_nowait()[1][mode], value)
                for output, value in (("Reasoning: off", off), ("Reasoning: on", on)):
                    os.write(self.tty, b"/rea")
                    self.expect("Toggle reasoning for this chat")
                    self.enter(b"", output)
                    self.assertTrue(requests.empty())
                    self.enter(b"Hello", "Visible reply")
                    self.assertEqual(requests.get_nowait()[1][mode], value)

    def test_provider_error_and_retry(self):
        with chat_stub("Recovered", fail_first=True) as (port, requests), self.terminal(port):
            self.enter(b"Failed", "Request failed: HTTP Error 503")
            self.enter(b"Retry", "Recovered")
            requests.get_nowait()
            self.assertEqual(requests.get_nowait()[1]["messages"], [
                {"role": "user", "content": "Retry"},
            ])
