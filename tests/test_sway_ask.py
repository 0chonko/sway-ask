import contextlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import importlib.machinery
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.error import URLError


ROOT = Path(__file__).resolve().parents[1]
loader = importlib.machinery.SourceFileLoader("chat", str(ROOT / "bin/sway-ask-chat"))
spec = importlib.util.spec_from_loader(loader.name, loader)
chat = importlib.util.module_from_spec(spec)
loader.exec_module(chat)


class ChatTests(unittest.TestCase):
    def setUp(self):
        self.config = {
            "base_url": "https://example.test/v1/",
            "provider": "Example",
            "model": "small",
            "system_prompt": "Be concise.",
        }

    def run_chat(self, lines, replies):
        output = io.StringIO()
        with patch("builtins.input", side_effect=lines), \
                patch.object(chat, "request_reply", side_effect=replies) as request, \
                contextlib.redirect_stdout(output):
            chat.chat(self.config)
        return output.getvalue(), request

    def test_header_and_system_prompt_commands(self):
        output, request = self.run_chat([
            "/system-prompt", "/system-prompt Use bullets.", "Hello",
            "/system-prompt --clear", "Again", "",
        ], ["Hi", "Hello again"])
        self.assertIn("Example", output)
        self.assertIn("small", output)
        self.assertIn("Be concise.", output)
        self.assertEqual(request.call_args_list[0].args[1], [
            {"role": "system", "content": "Use bullets."},
            {"role": "user", "content": "Hello"},
        ])
        self.assertEqual(request.call_args_list[1].args[1], [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi"},
            {"role": "user", "content": "Again"},
        ])

    def test_menu_and_unknown_commands_are_local(self):
        output, request = self.run_chat(["/", "/unknown", "/reasoning", ""], [])
        self.assertIn("Commands:\n  /system-prompt", output)
        self.assertIn("/reasoning [on | off]", output)
        self.assertIn("Unknown command", output)
        self.assertIn("Reasoning control is not configured", output)
        request.assert_not_called()

    def test_failure_does_not_pollute_history(self):
        output, request = self.run_chat(
            ["Failed question", "Retry", ""], [URLError("offline"), "OK"])
        self.assertIn("Request failed", output)
        self.assertEqual(request.call_args_list[1].args[1], [
            {"role": "system", "content": "Be concise."},
            {"role": "user", "content": "Retry"},
        ])

    def test_host_label_when_provider_omitted(self):
        del self.config["provider"]
        output, _ = self.run_chat([""], [])
        self.assertIn("example.test", output)

    def test_eof_exits(self):
        self.run_chat([EOFError()], [])

    def test_request_payload_and_auth(self):
        messages = [{"role": "user", "content": "Hello"}]
        response = io.BytesIO(b'{"choices":[{"message":{"content":"Hi"}}]}')
        with patch.dict(os.environ, {"SWAY_ASK_API_KEY": "test-key"}), \
                patch.object(chat, "urlopen", return_value=response) as open_url:
            self.assertEqual(chat.request_reply(self.config, messages), "Hi")
        request = open_url.call_args.args[0]
        self.assertEqual(request.full_url, "https://example.test/v1/chat/completions")
        self.assertEqual(request.get_header("Authorization"), "Bearer test-key")
        self.assertEqual(json.loads(request.data), {"model": "small", "messages": messages})

    def test_local_provider_needs_no_key(self):
        response = io.BytesIO(b'{"choices":[{"message":{"content":"Hi"}}]}')
        with patch.dict(os.environ, {}, clear=True), \
                patch.object(chat, "urlopen", return_value=response) as open_url:
            chat.request_reply(self.config, [])
        self.assertIsNone(open_url.call_args.args[0].get_header("Authorization"))

    def test_invalid_provider_response(self):
        for body in (b"{}", b"not json", b'{"choices":[{"message":{"content":null}}]}'):
            with self.subTest(body=body), \
                    patch.object(chat, "urlopen", return_value=io.BytesIO(body)):
                with self.assertRaises(ValueError):
                    chat.request_reply(self.config, [])

    def test_config_uses_xdg_path(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sway-ask"
            path.mkdir()
            (path / "config.toml").write_text((ROOT / "config.example.toml").read_text())
            with patch.dict(os.environ, {"XDG_CONFIG_HOME": directory}):
                self.assertEqual(chat.load_config()["model"], "llama3.2")
                (path / "config.toml").write_text('base_url = "file:///tmp"\nmodel = "x"')
                with self.assertRaises(ValueError):
                    chat.load_config()


class TerminalTests(unittest.TestCase):
    def test_tab_completes_command_only_at_start(self):
        with patch.object(chat.readline, "get_begidx", return_value=0):
            self.assertEqual(chat.complete_command("/sys", 0), "/system-prompt ")
            self.assertIsNone(chat.complete_command("/sys", 1))
            self.assertEqual(chat.complete_command("/rea", 0), "/reasoning ")
        with patch.object(chat.readline, "get_begidx", return_value=6):
            self.assertIsNone(chat.complete_command("/sys", 0))

    def test_markdown_renderer_and_plain_text_fallback(self):
        for error, expected in ((None, ""), (OSError("unavailable"), "**Reply**\n")):
            output = io.StringIO()
            with contextlib.redirect_stdout(output), patch.object(
                chat.subprocess, "run", side_effect=error
            ) as render:
                chat.render_reply("**Reply**\x1b", "/usr/bin/glow")
            self.assertEqual(render.call_args.kwargs["input"], "**Reply**")
            self.assertEqual(output.getvalue(), expected)


class IntegrationTests(unittest.TestCase):
    def test_chat_over_http(self):
        requests = []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                requests.append((
                    self.path,
                    json.loads(self.rfile.read(int(self.headers["Content-Length"]))),
                ))
                body = b'{"choices":[{"message":{"content":"Local test reply"}}]}'
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        with HTTPServer(("127.0.0.1", 0), Handler) as server:
            worker = threading.Thread(target=server.serve_forever)
            worker.start()
            try:
                with tempfile.TemporaryDirectory() as directory:
                    path = Path(directory) / "sway-ask"
                    path.mkdir()
                    (path / "config.toml").write_text(
                        f'base_url = "http://127.0.0.1:{server.server_port}/v1"\n'
                        'provider = "Local test"\nmodel = "test-model"\n'
                        'reasoning_control = "chat_template_kwargs"\n')
                    result = subprocess.run(
                        [os.sys.executable, str(ROOT / "bin/sway-ask-chat")],
                        input="/system-prompt Be brief.\nHello\n/reasoning\nAgain\n/reasoning off\nLast\n\n",
                        capture_output=True, text=True, timeout=10,
                        env={**os.environ, "XDG_CONFIG_HOME": directory, "SWAY_ASK_API_KEY": ""},
                    )
            finally:
                server.shutdown()
                worker.join()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Local test / test-model", result.stdout)
        self.assertIn("Local test reply", result.stdout)
        self.assertEqual(requests[0], ("/v1/chat/completions", {
            "model": "test-model",
            "chat_template_kwargs": {"enable_thinking": False},
            "messages": [
                {"role": "system", "content": "Be brief."},
                {"role": "user", "content": "Hello"},
            ],
        }))
        self.assertEqual(
            [payload["chat_template_kwargs"]["enable_thinking"] for _, payload in requests],
            [False, True, False],
        )


class InstallerTests(unittest.TestCase):
    def test_checkout_install_preserves_config(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            env = {**os.environ, "HOME": directory, "XDG_CONFIG_HOME": str(home / "config")}
            config = home / "config/sway-ask/config.toml"
            command = ["bash", str(ROOT / "install.sh")]
            subprocess.run(command, cwd=home, env=env, capture_output=True, check=True)
            for name in ("sway-ask", "sway-ask-chat"):
                launcher = home / ".local/bin" / name
                self.assertEqual(launcher.read_bytes(), (ROOT / "bin" / name).read_bytes())
                self.assertTrue(os.access(launcher, os.X_OK))
            self.assertEqual(config.read_bytes(), (ROOT / "config.example.toml").read_bytes())
            config.write_text("# custom config\n")
            subprocess.run(command, cwd=home, env=env, capture_output=True, check=True)
            self.assertEqual(config.read_text(), "# custom config\n")

    def test_stdin_install_downloads_selected_ref(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            with tarfile.open(home / "source.tar.gz", "w:gz") as archive:
                for path in ("bin/sway-ask", "bin/sway-ask-chat", "config.example.toml"):
                    archive.add(ROOT / path, arcname=f"sway-ask-test-ref/{path}")
            curl = home / "curl"
            curl.write_text(
                '#!/bin/sh\n'
                'test "$2" = https://github.com/0chonko/sway-ask/archive/test-ref.tar.gz || exit 1\n'
                'cat "$HOME/source.tar.gz"\n'
            )
            curl.chmod(0o755)
            env = {**os.environ, "HOME": directory, "XDG_CONFIG_HOME": str(home / "config"),
                   "PATH": f"{home}:{os.environ['PATH']}", "SWAY_ASK_REF": "test-ref"}
            subprocess.run(["bash"], input=(ROOT / "install.sh").read_bytes(),
                           cwd=home, env=env, capture_output=True, check=True)
            self.assertTrue((home / ".local/bin/sway-ask").is_file())
            self.assertTrue((home / "config/sway-ask/config.toml").is_file())


class LauncherTests(unittest.TestCase):
    def run_launcher(self, rect, focused, existing=False):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            (path / "swaymsg").write_text("""#!/usr/bin/env bash
case "$*" in
  '-t get_outputs') printf '%s\\n' "$OUTPUTS" ;;
  '-t get_tree')
    if [[ -e "$READY" ]]; then
      printf '{"app_id":"sway-ask"}\\n'
    else
      printf '%s\\n' "$TREE"
    fi ;;
  *) printf '%s\\n' "$*" >>"$LOG" ;;
esac
""")
            (path / "foot").write_text("""#!/usr/bin/env bash
printf '%s\\n' "$*" >>"$LOG"
touch "$READY"
""")
            for name in ("swaymsg", "foot"):
                (path / name).chmod(0o755)
            if existing:
                (path / "ready").touch()
            result = subprocess.run(
                ["bash", str(ROOT / "bin/sway-ask")], capture_output=True, text=True,
                env={
                    **os.environ,
                    "PATH": f"{path}:{os.environ['PATH']}",
                    "OUTPUTS": json.dumps([{"focused": True, "rect": rect}]),
                    "TREE": json.dumps({"focused": True, "type": "con", "rect": focused}),
                    "LOG": str(path / "log"),
                    "READY": str(path / "ready"),
                },
                timeout=10,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            return (path / "log").read_text()

    def test_open_on_negative_origin_monitor(self):
        output = self.run_launcher(
            {"x": -1920, "y": 0, "width": 1920, "height": 1080},
            {"y": 100, "height": 600},
        )
        self.assertIn("floating enable, resize set 520 432", output)
        self.assertIn("move absolute position -520 184", output)
        self.assertIn(str(ROOT / "bin/sway-ask-chat"), output)

    def test_small_output_is_clamped(self):
        output = self.run_launcher(
            {"x": 100, "y": 200, "width": 400, "height": 200},
            {"y": 200, "height": 20},
        )
        self.assertIn("resize set 400 200", output)
        self.assertIn("move absolute position 100 200", output)

    def test_toggle_only_closes_existing_panel(self):
        output = self.run_launcher({}, {}, existing=True)
        self.assertEqual(output.strip(), '[app_id="sway-ask"] kill')


if __name__ == "__main__":
    unittest.main()
