# Sway Ask

A hotkey, a question, back to work.

A small AI chat panel for Sway. Slides in at the right edge of the focused
monitor, near your active window. Press the same hotkey to close it.
Bring your own OpenAI-compatible provider, local or hosted.

![Sway Ask slides in, opens the slash menu, sets a system prompt, answers a question, and closes.](docs/demo.gif)

`Super+Shift+A` opens and closes the panel. Recorded in Sway with a local stub.
More demos: [reasoning and model switching](docs/reasoning.gif) ·
[switching saved profiles](docs/profiles.gif).

## Requirements

- Sway, foot, jq, Bash, `flock` (util-linux), Python 3.11+, and `prompt_toolkit` 3.x
- An OpenAI-compatible chat completions endpoint and an available model
- Optional: [Glow](https://github.com/charmbracelet/glow) for Markdown rendering

Install `python3-prompt-toolkit` on Debian, Ubuntu, or Fedora, or
`python-prompt_toolkit` on Arch. If you use a virtual environment, install
`prompt_toolkit` there and launch the panel with that Python on `PATH`.
No agent framework or cloud account required for local models.

## Quickstart

Once `v0.1.0` is published, run from any directory (no checkout or `sudo` needed):

```bash
curl -fsSL https://raw.githubusercontent.com/0chonko/sway-ask/v0.1.0/install.sh | SWAY_ASK_REF=v0.1.0 bash
```

The download requires `curl`, `tar`, and Bash. To install another version, change
the ref in both places. Before the tag is published, install from a checkout
with `bash install.sh`.

The installer copies the launchers to `~/.local/bin` and preserves any existing
provider config. It prints the binding without editing your Sway config.

On first launch, select a provider, confirm its endpoint, enter a model ID, and
optionally enter an API key. Use arrows to highlight a provider and Enter to
select it. For Claude models, use a compatible gateway such as OpenRouter.
Use `/connect` in the panel or `~/.local/bin/sway-ask-chat --setup` in a terminal
to manage saved profiles.

Add these lines to `~/.config/sway/config`:

```text
for_window [app_id="sway-ask"] floating enable, border pixel 2, move scratchpad
bindsym $mod+Shift+a exec $HOME/.local/bin/sway-ask
```

Replace any existing Sway Ask rule and any binding for that shortcut, then run
`swaymsg reload`. The scratchpad rule hides the panel until the slide-in starts.

## Provider configuration

| Provider | `base_url` | Example `model` |
|---|---|---|
| Ollama | `http://localhost:11434/v1` | `llama3.2` |
| OpenAI | `https://api.openai.com/v1` | `gpt-4.1-mini` |
| OpenRouter | `https://openrouter.ai/api/v1` | `openai/gpt-4.1-mini` |

Model availability and permissions depend on your provider.
There is no automatic provider fallback.
Hosted providers use API keys; signing in to ChatGPT or another provider's
consumer app is not supported.

See [provider configuration](docs/providers.md) for profile files, environment
keys, legacy migration, and custom reasoning payloads.

## Chat commands

Type `/` at the start of the prompt to open the command dropdown. Keep typing to
filter, use Up/Down to highlight, and press Enter to run the selected command.
Use Tab instead to insert it without running it. Escape dismisses the dropdown.

- `/system-prompt Be brief. Use short bullet points.` changes reply instructions.
- `/system-prompt` opens an input for new instructions. Submit it blank to see the current instructions.
- `/system-prompt --clear` removes them.
- `/reasoning` toggles reasoning; `/reasoning on` and `/reasoning off` set it explicitly.
- `/connect` opens a profile dropdown. Type to filter, use Up/Down to highlight,
  and press Enter to select. `/connect SAIA` switches directly to SAIA if saved.
- `/connect --add Ollama` adds a profile without overwriting SAIA. `/connect --edit [name]`
  edits a saved profile, defaulting to the current one. Leave the key blank to
  keep it for the same endpoint, or enter `--clear` to remove it.
- `/model` lists models from the current provider when available. Choose a number
  or type an ID. `/model <id>` sets a model directly without discovery.

Profile and model changes persist and start a fresh chat. Cancelling leaves the
chat and settings unchanged.

Commands are handled locally, not sent as user messages. Instructions are sent
as a system message on each subsequent request. `/system-prompt` changes only
the current session; use `/connect --edit` to set a persistent default.
They guide the model, not guarantee its behavior.

`/reasoning check` looks up model support in OpenRouter's public catalog
without sending your model ID, chat, or API key. Some providers need an
[explicit reasoning preset](docs/providers.md#reasoning-controls).

An empty line, Ctrl+D, or Ctrl+C exits. Up/down recalls input for this session.
Replies render as Markdown in interactive terminals if Glow is installed.
Otherwise they are printed as plain text.
Failed requests don't enter the conversation history.

## Privacy and limits

Only typed messages, the system prompt, and the current conversation are sent
to the configured endpoint. No clipboard access, selected-text capture, command
execution, or on-disk conversation history. Replies are not copied automatically.
Chat closes and history resets when you toggle the panel off.

Remote endpoints require HTTPS. Plain HTTP is allowed only on loopback.
API keys can be saved in the owner-only profile file or supplied via the
environment as described above. Don't share that file or commit secrets.
The configured provider's data policies still apply.

Version 0.1.0 uses non-streaming requests with a 180-second network timeout.
It requires text responses from `/chat/completions`; provider-specific model
options and agent/tool calls are not supported.

## Uninstall

Remove `~/.local/bin/sway-ask` and `~/.local/bin/sway-ask-chat`. Remove the two
Sway config lines you added above and run `swaymsg reload`. If you also want
to remove saved profiles and any legacy credentials, delete the `sway-ask`
directory under `${XDG_CONFIG_HOME:-$HOME/.config}`.

## Development

See [development notes](docs/development.md) for internals, troubleshooting,
test commands, and how to regenerate the demos.

## License

MIT
