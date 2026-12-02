import contextlib
from http.client import IncompleteRead
import importlib.machinery
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import URLError

if __package__:
    from .chat_stub import chat_stub
else:
    from chat_stub import chat_stub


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
        with patch("builtins.input", side_effect=lines) as read_line, \
                patch.object(chat, "request_reply", side_effect=replies) as request, \
                contextlib.redirect_stdout(output):
            chat.chat(self.config, read_line)
        return output.getvalue(), request

    def test_reasoning_check_reports_catalog_status(self):
        catalog = {"data": [
            {"id": "openai/small", "reasoning": {"mandatory": False}},
            {"id": "openai/always", "reasoning": {"mandatory": True}},
            {"id": "openai/other", "supported_parameters": []},
            {"id": "openai/alias", "supported_parameters": ["reasoning"]},
        ]}
        self.config["base_url"] = "https://api.openai.com/v1"
        for model, expected in (("small", "supported"), ("always", "mandatory"),
                                ("other", "not supported"), ("missing", "unknown"), ("alias", "unknown")):
            with self.subTest(model=model), \
                    patch.object(chat, "urlopen", return_value=io.StringIO(json.dumps(catalog))) as fetch:
                self.config["model"] = model
                output, request = self.run_chat(["/reasoning check", ""], [])
                self.assertIn(f"Reasoning support (OpenRouter): {expected}\n", output)
                fetch.assert_called_once()
                lookup = fetch.call_args.args[0]
                self.assertEqual(lookup.full_url, "https://openrouter.ai/api/v1/models")
                self.assertIsNone(lookup.get_header("Authorization"))
                request.assert_not_called()

    def test_automatic_reasoning_uses_catalog_before_changing_requests(self):
        self.config.update(base_url="https://openrouter.ai/api/v1", model="example/small")
        for entry, expected, states in (
            ({"reasoning": {"mandatory": False}}, "Reasoning: off", [None, True, False]),
            ({"reasoning": {"mandatory": True}}, "Reasoning is mandatory", [None, True, True]),
            ({"supported_parameters": []}, "not supported", [None, None, None]),
            ({"supported_parameters": ["reasoning"]}, "unknown", [None, None, None]),
            (None, "unknown", [None, None, None]),
        ):
            with self.subTest(entry=entry), patch.object(chat, "urlopen") as fetch:
                if entry is None:
                    fetch.side_effect = OSError("offline")
                else:
                    catalog = {"data": [{"id": self.config["model"], **entry}]}
                    fetch.side_effect = lambda *a, **kw: io.StringIO(json.dumps(catalog))
                output, request = self.run_chat([
                    "Before", "/reasoning on", "After on", "/reasoning off", "After off", "",
                ], ["Hi"] * 3)
                self.assertIn(expected, output)
                self.assertEqual([call.args[2] for call in request.call_args_list], states)
                if entry is not None and "reasoning" in entry:
                    fetch.assert_called_once()

    def test_unadvertised_effort_is_not_sent(self):
        self.config.update(base_url="https://api.openai.com/v1", model="small")
        catalog = {"data": [{"id": "openai/small", "reasoning": {"supported_efforts": ["high"]}}]}
        with patch.object(chat, "urlopen", return_value=io.StringIO(json.dumps(catalog))):
            output, request = self.run_chat(["/reasoning on", "Hello", ""], ["Hi"])
        self.assertIn("Reasoning effort 'low' is not advertised", output)
        self.assertIsNone(request.call_args.args[2])

    def test_header_and_system_prompt_commands(self):
        with patch("prompt_toolkit.prompt", return_value=""):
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
        output, request = self.run_chat(["/", "/unknown", "/reasoning invalid", ""], [])
        self.assertIn("Commands:\n  /system-prompt", output)
        self.assertIn("/reasoning [on | off | check]", output)
        self.assertIn("Unknown command", output)
        self.assertIn("Usage: /reasoning", output)
        request.assert_not_called()

    def test_failure_does_not_pollute_history(self):
        for error in (URLError("offline"), IncompleteRead(b"partial", 1)):
            with self.subTest(error=error):
                output, request = self.run_chat(["Failed question", "Retry", ""], [error, "OK"])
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
        with patch.dict(os.environ, {"SWAY_ASK_API_KEY": "test-key",
                                     "SWAY_ASK_API_KEY_BASE_URL": "https://example.test/v1"}), \
                patch.object(chat, "urlopen", return_value=response) as open_url:
            self.assertEqual(chat.request_reply(self.config, messages), "Hi")
        request = open_url.call_args.args[0]
        self.assertEqual(request.full_url, "https://example.test/v1/chat/completions")
        self.assertEqual(request.get_header("Authorization"), "Bearer test-key")
        self.assertEqual(json.loads(request.data), {"model": "small", "messages": messages})

    def test_reasoning_presets_and_override(self):
        messages = [{"role": "user", "content": "Hello"}]
        for host, control, expected in (
            ("openrouter.ai", None, {"reasoning": {"enabled": True}}),
            ("api.openai.com", None, {"reasoning_effort": "low"}),
            ("api.anthropic.com", "thinking",
             {"thinking": {"type": "enabled", "budget_tokens": 1024}, "max_tokens": 4096}),
            ("api.together.ai", "reasoning", {"reasoning": {"enabled": True}}),
            ("api.groq.com", None, {"reasoning_effort": "low"}),
            ("saia.gwdg.de", None, {}),
            ("saia.gwdg.de", {"enable": {"enable_thinking": True},
                             "disable": {"enable_thinking": False}}, {"enable_thinking": True}),
            ("openrouter.ai", "none", {}),
        ):
            with self.subTest(host=host, control=control), patch.object(chat, "api_json") as api:
                api.return_value = {"choices": [{"message": {"content": "Hi"}}]}
                config = chat.validate_config({
                    "base_url": f"https://{host}/v1", "model": "qwen/qwen3.8-27b",
                    "reasoning_control": control,
                })
                base = {"model": config["model"], "messages": messages}
                chat.request_reply(config, messages)
                self.assertEqual(api.call_args.args[2],
                                 {**base, **((chat.reasoning_control(config) or {}).get("disable", {})
                                             if control else {})})
                chat.request_reply(config, messages, True)
                self.assertEqual(api.call_args.args[2], {**base, **expected})
                chat.request_reply(config, messages, False)
                self.assertEqual(api.call_args.args[2],
                                 {**base, **(chat.reasoning_control(config) or {}).get("disable", {})})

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
                active, profiles = chat.load_profiles()
                self.assertEqual(profiles[active]["model"], "llama3.2")
                for url in ("file:///tmp", "http://example.test/v1", "https://user@example.test/v1"):
                    (path / "config.toml").write_text(f'base_url = "{url}"\nmodel = "x"')
                    with self.subTest(url=url), self.assertRaises(ValueError):
                        chat.load_profiles()

    def test_empty_xdg_config_home_uses_default(self):
        with patch.dict(os.environ, {"XDG_CONFIG_HOME": ""}):
            self.assertEqual(chat.config_dir(), Path.home() / ".config/sway-ask")

    def test_auth_stays_with_its_endpoint(self):
        config = {**self.config, "api_key": "saved", "key_base_url": "https://example.test/v1"}
        with patch.dict(os.environ, {"SWAY_ASK_API_KEY": "env",
                                     "SWAY_ASK_API_KEY_BASE_URL": "https://example.test/v1"}, clear=True), \
                patch.object(chat, "urlopen", side_effect=lambda *a, **k: io.BytesIO(b"{}")) as open_url:
            chat.api_json(config, "/models")
            chat.api_json({**config, "base_url": "http://127.0.0.1:11434/v1"}, "/models")
            with patch.dict(os.environ, {"SWAY_ASK_API_KEY_BASE_URL": ""}):
                chat.api_json(config, "/models")
            with self.assertRaises(ValueError):
                chat.api_json({**config, "base_url": "http://example.test/v1"}, "/models")
        self.assertEqual([call.args[0].get_header("Authorization")
                          for call in open_url.call_args_list], ["Bearer env", None, "Bearer saved"])

    def test_legacy_profile_survives_switch_and_failed_save(self):
        with tempfile.TemporaryDirectory() as directory, \
                patch.object(chat, "config_dir", return_value=Path(directory)):
            path = Path(directory)
            (path / "config.toml").write_text(
                'provider = "SAIA"\nbase_url = "https://example.test/v1/"\nmodel = "saia"\n'
                'system_prompt = "Be brief."\nreasoning_control = "chat_template_kwargs"\n')
            (path / "credentials.json").write_text('{"https://example.test/v1": "saved"}')
            active, profiles = chat.load_profiles()
            self.assertEqual(active, "SAIA")
            self.assertEqual(profiles[active]["api_key"], "saved")
            self.assertEqual(profiles[active]["system_prompt"], "Be brief.")
            self.assertEqual(profiles[active]["reasoning_control"], "chat_template_kwargs")
            profiles["Ollama"] = {"base_url": "http://localhost:11434/v1", "model": "llama"}
            chat.save_profiles("Ollama", profiles)
            with patch.object(Path, "replace", side_effect=OSError("disk failure")), \
                    self.assertRaises(OSError):
                chat.save_profiles("SAIA", profiles)
            self.assertEqual(chat.load_profiles(), ("Ollama", profiles))
            self.assertEqual(len(list(path.iterdir())), 3)
            name, _ = chat.connect("Ollama", profiles, "saia", False)
            chat.save_profiles(name, profiles)
            self.assertEqual(chat.load_profiles(), ("SAIA", profiles))

    def test_edit_blank_keeps_key_only_for_same_endpoint(self):
        config = {**self.config, "api_key": "saved", "key_base_url": "https://example.test/v1"}
        for url, key, expected in ((config["base_url"], "", "saved"),
                                   (config["base_url"], "--clear", None),
                                   ("http://localhost:11434/v1", "", None)):
            with self.subTest(url=url, key=key), patch("prompt_toolkit.PromptSession") as session:
                session.return_value.prompt.side_effect = [url, "small", key, "Be concise.", ""]
                _, settings = chat.setup({"Example": config}, "Example", config)
                self.assertEqual(settings.get("api_key"), expected)

    def test_edit_reasoning_default_stays_with_endpoint_and_model(self):
        config = {**self.config, "reasoning_control": "chat_template_kwargs"}
        for url, model, expected in (
            (config["base_url"], "small", "chat_template_kwargs"),
            (config["base_url"], "other", None),
            ("https://other.test/v1", "small", None),
        ):
            with self.subTest(url=url, model=model), patch("prompt_toolkit.PromptSession") as session:
                prompt = session.return_value.prompt
                prompt.side_effect = [url, model, "", "", ""]
                chat.setup({"Example": config}, "Example", config)
                self.assertEqual(prompt.call_args.kwargs["default"], expected or "")


class TerminalTests(unittest.TestCase):
    def test_matches_only_command_prefixes(self):
        self.assertEqual(list(chat.command_matches("/")), list(chat.COMMANDS))
        self.assertEqual(list(chat.command_matches("/sys")), ["/system-prompt"])
        for text in ("https://example.test", "Use /sys", "/tmp/file", "/reasoning "):
            self.assertEqual(list(chat.command_matches(text)), [])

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
        with chat_stub("Local test reply") as (port, requests), \
                tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sway-ask"
            path.mkdir()
            (path / "config.toml").write_text(
                f'base_url = "http://127.0.0.1:{port}/v1"\n'
                'provider = "Local test"\nmodel = "test-model"\n'
                'reasoning_control = "chat_template_kwargs"\n')
            result = subprocess.run(
                [os.sys.executable, str(ROOT / "bin/sway-ask-chat")],
                input="/system-prompt Be brief.\nHello\n/reasoning\nAgain\n/reasoning off\nLast\n\n",
                capture_output=True, text=True, timeout=10,
                env={**os.environ, "XDG_CONFIG_HOME": directory, "SWAY_ASK_API_KEY": ""},
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Local test / test-model", result.stdout)
        self.assertIn("Local test reply", result.stdout)
        captured = [requests.get_nowait() for _ in range(3)]
        self.assertTrue(requests.empty())
        self.assertEqual(captured[0], ("/v1/chat/completions", {
            "model": "test-model",
            "chat_template_kwargs": {"enable_thinking": False},
            "messages": [
                {"role": "system", "content": "Be brief."},
                {"role": "user", "content": "Hello"},
            ],
        }))
        self.assertEqual(
            [payload["chat_template_kwargs"]["enable_thinking"] for _, payload in captured],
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
            for name in ("sway-ask", "sway-ask-chat", "sway-ask-kwin"):
                launcher = home / ".local/bin" / name
                self.assertEqual(launcher.read_bytes(), (ROOT / "bin" / name).read_bytes())
                self.assertTrue(os.access(launcher, os.X_OK))
            self.assertFalse(config.exists())
            config.write_text("# custom config\n")
            subprocess.run(command, cwd=home, env=env, capture_output=True, check=True)
            self.assertEqual(config.read_text(), "# custom config\n")

    def test_stdin_install_defaults_to_main(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            with tarfile.open(home / "source.tar.gz", "w:gz") as archive:
                for path in ("bin/sway-ask", "bin/sway-ask-chat"):
                    archive.add(ROOT / path, arcname=f"sway-ask-main/{path}")
            curl = home / "curl"
            curl.write_text(
                '#!/bin/sh\n'
                'test "$2" = "https://github.com/0chonko/sway-ask/archive/main.tar.gz" || exit 1\n'
                'cat "$HOME/source.tar.gz"\n'
            )
            curl.chmod(0o755)
            env = {key: value for key, value in os.environ.items() if key != "SWAY_ASK_REF"}
            env.update(HOME=directory, PATH=f"{home}:{os.environ['PATH']}")
            subprocess.run(["bash"], input=(ROOT / "install.sh").read_bytes(),
                           cwd=home, env=env, capture_output=True, check=True)
            self.assertTrue((home / ".local/bin/sway-ask-chat").is_file())

    def test_stdin_install_downloads_selected_ref(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            with tarfile.open(home / "source.tar.gz", "w:gz") as archive:
                for path in ("bin/sway-ask", "bin/sway-ask-chat", "bin/sway-ask-kwin", "config.example.toml"):
                    archive.add(ROOT / path, arcname=f"sway-ask-test-ref/{path}")
            curl = home / "curl"
            curl.write_text(
                '#!/bin/sh\n'
                'test "$2" = "https://github.com/0chonko/sway-ask/archive/$EXPECTED_REF.tar.gz" || exit 1\n'
                'cat "$HOME/source.tar.gz"\n'
            )
            curl.chmod(0o755)
            env = {**os.environ, "HOME": directory, "XDG_CONFIG_HOME": str(home / "config"),
                   "PATH": f"{home}:{os.environ['PATH']}", "SWAY_ASK_REF": "test-ref",
                   "EXPECTED_REF": "test-ref"}
            subprocess.run(["bash"], input=(ROOT / "install.sh").read_bytes(),
                           cwd=home, env=env, capture_output=True, check=True)
            self.assertTrue((home / ".local/bin/sway-ask").is_file())
            self.assertFalse((home / "config/sway-ask/config.toml").exists())

    def test_missing_deps_are_reported_and_installed_with_flag(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            fake_bin = home / "bin"
            fake_bin.mkdir()
            for cmd in ("install", "dirname", "grep", "cat", "rm"):
                target = shutil.which(cmd)
                if target:
                    (fake_bin / cmd).symlink_to(target)
            log = home / "dnf.log"
            dnf = fake_bin / "dnf"
            dnf.write_text(f'#!/bin/sh\nprintf "%s\\n" "$*" >> "{log}"\n')
            dnf.chmod(0o755)
            env = {"HOME": directory, "XDG_CONFIG_HOME": str(home / "config"),
                   "XDG_CURRENT_DESKTOP": "sway", "PATH": str(fake_bin)}
            bash = shutil.which("bash")
            res = subprocess.run([bash, str(ROOT / "install.sh")],
                                 cwd=home, env=env, capture_output=True, text=True, check=True)
            self.assertIn("Missing runtime dependencies:", res.stdout)
            self.assertIn("sudo dnf install -y foot util-linux python3 python3-prompt-toolkit jq", res.stdout)
            self.assertFalse(log.exists())
            subprocess.run([bash, str(ROOT / "install.sh"), "--install-deps"],
                           cwd=home, env=env, capture_output=True, text=True, check=True)
            self.assertEqual(log.read_text().strip(),
                             "install -y foot util-linux python3 python3-prompt-toolkit jq")


class LauncherTests(unittest.TestCase):
    def run_launcher(self, rect, focused, existing=False, calls=1):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            (path / "swaymsg").write_text("""#!/usr/bin/env bash
case "$*" in
  '-t get_outputs') printf '%s\\n' "$OUTPUTS" ;;
  '-t get_tree')
    if [[ -e "$READY" ]]; then
      printf '{"app_id":"sway-ask","visible":false}\\n'
    else
      printf '%s\\n' "$TREE"
    fi ;;
  *) printf '%s\\n' "$*" >>"$LOG" ;;
esac
""")
            (path / "foot").write_text("""#!/usr/bin/env bash
printf '%s\\n' "$*" >>"$LOG"
sleep 0.1
touch "$READY"
""")
            for name in ("swaymsg", "foot"):
                (path / name).chmod(0o755)
            if existing:
                (path / "ready").touch()
            env = {
                **os.environ,
                "PATH": f"{path}:{os.environ['PATH']}",
                "XDG_RUNTIME_DIR": directory,
                "OUTPUTS": json.dumps([] if rect is None else [
                    {"focused": True, "active": True, "rect": rect},
                ]),
                "TREE": json.dumps({"focused": True, "type": "con", "rect": focused}),
                "LOG": str(path / "log"),
                "READY": str(path / "ready"),
            }
            processes = [subprocess.Popen(["bash", ROOT / "bin/sway-ask"],
                                          stderr=subprocess.PIPE, text=True, env=env)
                         for _ in range(calls)]
            for process in processes:
                _, error = process.communicate(timeout=10)
                if rect is None:
                    self.assertEqual(process.returncode, 1)
                    self.assertFalse((path / "log").exists())
                    return error
                self.assertEqual(process.returncode, 0, error)
            return (path / "log").read_text()

    def test_requires_an_active_focused_output(self):
        self.assertIn("No active, focused Sway output found.", self.run_launcher(None, {}))

    def test_open_on_negative_origin_monitor(self):
        output = self.run_launcher(
            {"x": -1920, "y": 0, "width": 1920, "height": 1080},
            {"y": 100, "height": 600},
        )
        self.assertIn("scratchpad show, floating disable, floating enable, "
                      "resize set 520 432, move absolute position 0 184", output)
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

    def test_concurrent_toggles_open_only_one_panel(self):
        output = self.run_launcher({"x": 0, "y": 0, "width": 1920, "height": 1080},
                                   {"y": 0, "height": 1080}, calls=2)
        self.assertEqual(output.count("--app-id=sway-ask"), 1)
        self.assertTrue(output.rstrip().endswith('[app_id="sway-ask"] kill'))


if __name__ == "__main__":
    unittest.main()
