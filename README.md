# Sway Ask

A hotkey, a question, back to work.

A small AI chat panel for Sway. Slides in at the right edge of the focused
monitor, near your active window. Press the same hotkey to close it.
Bring your own OpenAI-compatible provider, local or hosted.

![Sway Ask slides in on an empty desktop, sets a system prompt, answers a question, and closes.](docs/demo.gif)

`Super+Shift+A` opens and closes the panel. Recorded in Sway with a local demo endpoint.

## Requirements

- Sway, foot, jq, Bash, Python 3.11+, and `prompt_toolkit` 3.x for the interactive prompt
- An OpenAI-compatible chat completions endpoint and an available model
- Optional: [Glow](https://github.com/charmbracelet/glow) for Markdown rendering

Install `python3-prompt-toolkit` on Debian, Ubuntu, or Fedora, or
`python-prompt_toolkit` on Arch. If you use a virtual environment, install
`prompt_toolkit` there and launch the panel with that Python on `PATH`.
No agent framework or cloud account required for local models.

## Quickstart

Run from any directory (no checkout or `sudo` needed):

```bash
curl -fsSL https://raw.githubusercontent.com/0chonko/sway-ask/main/install.sh | bash
```

The download requires `curl`, `tar`, and Bash. It installs from `main` by default;
to select a tag or commit, replace `bash` on the right of the pipe with
`SWAY_ASK_REF=YOUR_REF bash`. From a checkout, run `bash install.sh` instead.

The installer copies the launchers to `~/.local/bin` and preserves any existing
provider config. It prints the binding without editing your Sway config.

On first launch, select a provider, confirm its endpoint, enter a model ID, and
optionally enter an API key. Use arrows to highlight a provider and Enter to
select it. Enter advances each setup field. For Claude models, use a compatible gateway such as
OpenRouter. Use `/connect` in the panel or run `~/.local/bin/sway-ask-chat --setup`
from a terminal to change providers.

Add these lines to `~/.config/sway/config`:

```text
for_window [app_id="sway-ask"] floating enable, border pixel 2
bindsym $mod+Shift+a exec $HOME/.local/bin/sway-ask
```

Replace any existing binding for that shortcut, then run `swaymsg reload`.

The wizard stores a supplied key in a separate owner-only `credentials.json`
file and uses it only for the chosen base URL. Alternatively, leave the key
blank and expose `SWAY_ASK_API_KEY` to your Sway session. The environment
variable takes precedence over a saved key.
Exporting it in a terminal only affects commands launched from that terminal,
not hotkeys in an already-running Sway session.
For a quick terminal test without saving a key in shell history:

```bash
read -rsp 'API key: ' SWAY_ASK_API_KEY; echo; export SWAY_ASK_API_KEY; ./bin/sway-ask
```

You can also run `~/.local/bin/sway-ask-chat` directly without Sway or foot.

## Provider configuration

Config lives at `$XDG_CONFIG_HOME/sway-ask/config.toml`, or
`~/.config/sway-ask/config.toml` by default.

| Provider | `base_url` | Example `model` |
|---|---|---|
| Ollama | `http://localhost:11434/v1` | `llama3.2` |
| OpenAI | `https://api.openai.com/v1` | `gpt-4.1-mini` |
| OpenRouter | `https://openrouter.ai/api/v1` | `openai/gpt-4.1-mini` |

Set `provider` to a display label. If omitted, the endpoint host is shown.
Both **provider and model** appear in the chat header.
Model availability and permissions depend on your provider.
There is no automatic provider fallback.
Hosted providers use API keys; signing in to ChatGPT or another provider's
consumer app is not supported.

## Chat commands

Type `/` at the start of the prompt to open the command dropdown. Keep typing to
filter, use Up/Down to highlight, and press Enter to run the selected command.
Use Tab instead to insert it without running it. Escape dismisses the dropdown.

- `/system-prompt Be brief. Use short bullet points.` changes reply instructions.
- `/system-prompt` opens an input for new instructions. Submit it blank to see the current instructions.
- `/system-prompt --clear` removes them.
- `/reasoning` toggles reasoning; `/reasoning on` and `/reasoning off` set it explicitly.
- `/connect` reopens provider setup. Completing setup starts a fresh chat; cancelling keeps the current one.

Commands are handled locally, not sent as user messages. Instructions are sent
as a system message on each subsequent request. Changes apply only to the
current session; set `system_prompt` in the config for a persistent default.
They guide the model, not guarantee its behavior.

Reasoning control is opt-in per model. Set `reasoning_control = "chat_template_kwargs"`
for SAIA models supporting `enable_thinking`, or `"reasoning_effort"` for endpoints
and models that accept both `none` and `low`. With either option, reasoning starts
off in each new chat. Without one, the provider's default behavior is unchanged.

An empty line, Ctrl+D, or Ctrl+C exits. Up/down recalls input for this session.
Replies render as Markdown in interactive terminals if Glow is installed.
Otherwise they are printed as plain text.
Failed requests don't enter the conversation history.

## Privacy and limits

Only typed messages, the system prompt, and the current conversation are sent
to the configured endpoint. No clipboard access, selected-text capture, command
execution, or on-disk conversation history. Replies are not copied automatically.
Chat closes and history resets when you toggle the panel off.

Use HTTPS for hosted endpoints. Your API key comes only from
`SWAY_ASK_API_KEY`; don't put secrets in this repo.
The configured provider's data policies still apply.

Version 0.1.0 uses non-streaming requests with a 180-second network timeout.
It requires text responses from `/chat/completions`; provider-specific model
options and agent/tool calls are not supported.

## Checks

```bash
bash -n bin/sway-ask && bash -n install.sh
python3 -m unittest discover -s tests -v
```

The standard suite includes PTY tests for the slash command dropdown,
input recall, turn separators and role labels, the shortcut footer, and
recovery from a provider error.

Run the Sway UI suite in a fresh Docker container, or locally as a non-root
user with `sway`, `foot`, `jq`, `python3`, `prompt_toolkit`, `wtype`, `grim`,
and a monospace font:

```bash
bash tests/sway/run.sh
bash tests/sway/run.sh --local
```

The suite uses isolated headless Sway sessions and a local chat stub. It
checks the hotkey, focus and placement on two outputs, terminal exit keys,
and conversation reset on reopening. No API key, GPU, or running desktop
is needed. On failure, look in `sway-test-artifacts/` for per-test logs and
screenshots. GitHub Actions runs the container suite.

Before tagging a release, also check placement on a scaled physical output.
When the focused window is floating, the panel currently centers on the output
rather than the window.

## License

MIT
