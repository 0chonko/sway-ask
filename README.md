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
select it. For Claude models, use a compatible gateway such as OpenRouter.
Use `/connect` in the panel or `~/.local/bin/sway-ask-chat --setup` in a terminal
to manage saved profiles.

Add these lines to `~/.config/sway/config`:

```text
for_window [app_id="sway-ask"] floating enable, border pixel 2
bindsym $mod+Shift+a exec $HOME/.local/bin/sway-ask
```

Replace any existing binding for that shortcut, then run `swaymsg reload`.

The wizard stores a supplied key in the owner-only profile file and uses it
only for that API base URL. Alternatively, set `SWAY_ASK_API_KEY` and
`SWAY_ASK_API_KEY_BASE_URL`. The environment key overrides the saved key only
when the URL matches. A key without a matching URL is ignored.
For a quick test without saving a key in shell history (use your profile's URL):

```bash
read -rsp 'API key: ' SWAY_ASK_API_KEY; echo; SWAY_ASK_API_KEY="$SWAY_ASK_API_KEY" SWAY_ASK_API_KEY_BASE_URL=https://api.openai.com/v1 ~/.local/bin/sway-ask-chat; unset SWAY_ASK_API_KEY
```

For the hotkey to see these variables, set them in the Sway session environment
before starting Sway. The chat command above works without Sway or foot.

## Provider configuration

Profiles live in `profiles.json` under `$XDG_CONFIG_HOME/sway-ask` (default:
`~/.config/sway-ask`). Existing `config.toml` and `credentials.json` files are
read until the first profile save, then left untouched for rollback. Once
imported, changes to those old files have no effect. If a migrated key is
cleared in the app, remove the old `credentials.json` too if you no longer
want that copy on disk.

| Provider | `base_url` | Example `model` |
|---|---|---|
| Ollama | `http://localhost:11434/v1` | `llama3.2` |
| OpenAI | `https://api.openai.com/v1` | `gpt-4.1-mini` |
| OpenRouter | `https://openrouter.ai/api/v1` | `openai/gpt-4.1-mini` |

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
as a system message on each subsequent request. Changes apply only to the
current session; use `/connect --edit` to set a persistent default.
They guide the model, not guarantee its behavior.

Run `/reasoning check` to look up the current model in OpenRouter's public
catalog. The lookup downloads the catalog without sending your model ID, chat,
or API key. An unlisted model or an alias without reasoning metadata reports
`unknown`.

Leave **Reasoning control** blank in `/connect --edit` to use an automatic
preset: `reasoning.enabled` for OpenRouter, or `reasoning_effort` for OpenAI
and Groq's Qwen 3.8 27B. The first toggle checks advertised capability before
changing the setting. Unknown or unsupported models keep the provider default;
mandatory reasoning cannot be turned off automatically. Catalog support does
not guarantee that a different endpoint honors the same parameters.
For other endpoints or unlisted models, pick a preset only if its fields match
your model's Chat Completions API. Choose `none` to disable the local toggle.

For another request format, set `reasoning_control` in `config.toml` (before
profile setup), or edit the corresponding profile in `profiles.json` if it
already exists. For example, in TOML:

```toml
reasoning_control = { enable = { enable_thinking = true }, disable = { enable_thinking = false } }
```

See [example payloads](reasoning-controls.example.toml). `/model` remembers
explicit controls within the profile; changing the endpoint clears them.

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
