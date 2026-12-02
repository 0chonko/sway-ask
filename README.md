# Sway Ask

**Ask AI without leaving your Wayland workspace.**

Tired of riding shotgun while an agent does the work? Sway Ask gives you a
second opinion, not an autopilot. Get unstuck, make the call yourself, and
keep getting better at your craft—all while keeping that focus locked in.

Committed a WIP too early? Press <kbd>Super</kbd>+<kbd>Shift</kbd>+<kbd>A</kbd>,
ask your Qwen3 Coder profile how to undo it without unstaging your changes,
and press the same keys to get back to your terminal. No browser tab, no
workspace switch.

[**Try Sway Ask →**](#quickstart) · [See profiles in action](#make-it-yours)

![Sway Ask opens beside a Git log and shows how to undo an unpushed commit while keeping the changes staged.](docs/demo.gif)

*Demo replies are simulated.*

**Stays on your screen.** The panel opens on the focused monitor, next to the
window you're using. **Runs with your model.** Use Ollama locally or bring a
hosted OpenAI-compatible endpoint. **Starts fresh.** Closing the panel clears
the chat; nothing reads your clipboard or grabs selected text.

## Quickstart

### 1. Install

You'll need Sway, Hyprland, or Plasma Wayland, plus foot, Bash, `flock`, Python 3.11+, and
`prompt_toolkit` 3.x ([dependency notes](#requirements)).

```bash
git clone https://github.com/0chonko/sway-ask.git
cd sway-ask
bash install.sh
```

Already cloned? Just run `bash install.sh`. No `sudo` needed: it installs to
`~/.local/bin` without editing your desktop config or replacing provider settings.

### 2. Bind the hotkey

On **Hyprland** (tested on 0.57), install `jq` and add this to your Lua config:

```lua
hl.bind("SUPER + SHIFT + A", hl.dsp.exec_cmd(os.getenv("HOME") .. "/.local/bin/sway-ask"))
```

On **Plasma Wayland**, install the Python `dbus` and GObject bindings for `python3`
(e.g. `python3-dbus` and `python3-gi` on Debian). In System Settings → Keyboard →
Shortcuts, add a command for `~/.local/bin/sway-ask` using its absolute path.

On **Sway**, install `jq` and configure the binding below.

Add this to `~/.config/sway/config` (or the Sway config you use), then run
`swaymsg reload`:

```text
for_window [app_id="sway-ask"] floating enable, border pixel 2, move scratchpad
bindsym $mod+Shift+a exec $HOME/.local/bin/sway-ask
```

<details>
<summary>Use a different shortcut</summary>

The shortcut is set in your Sway config, not in Sway Ask's settings.
Change `$mod+Shift+a` to any unused shortcut, for example `$mod+F12`. `$mod`
is the modifier defined in your Sway config (often the Super key). If you
already have a Sway Ask binding, edit it in place. Save and run `swaymsg reload`.
The same shortcut opens and closes the panel. Keep the `for_window` rule
unchanged: it hides the panel until the slide-in starts.

</details>

### 3. Ask something

Press <kbd>Super</kbd>+<kbd>Shift</kbd>+<kbd>A</kbd> if `$mod` is Super.
Select a provider with the arrow keys and Enter, confirm its endpoint, and
enter a model ID and API key if needed. Try
`Undo my last unpushed commit but keep changes staged?`

## Make it yours

| Switch saved profiles | Tune the active chat |
|---|---|
| ![The profile picker switches from Qwen3 Coder on OpenRouter to Qwen3 8B on Ollama.](docs/profiles.gif) | ![The Research profile uses Qwen3.5 to diagnose why a script fails from a Sway keybind.](docs/reasoning.gif) |
| `/connect` switches from hosted **Qwen3 Coder** to local **Qwen3 8B**, endpoint and model together. | `/reasoning` turns on reasoning for the current chat, here with **Qwen3.5 397B** in the Research profile. |

Add or edit profiles from `/connect`. Each profile keeps its own endpoint,
model, and optional credentials and reply instructions. For shorter answers
in the active profile, try `/system-prompt Be brief.`

## Requirements

- Sway or Hyprland with `jq`, or Plasma Wayland with Python D-Bus and GObject bindings
- foot, Bash, `flock` (util-linux), Python 3.11+, and `prompt_toolkit` 3.x
- An OpenAI-compatible chat completions endpoint and an available model
- Optional: [Glow](https://github.com/charmbracelet/glow) for Markdown rendering

Install `python3-prompt-toolkit` on Debian, Ubuntu, or Fedora, or
`python-prompt_toolkit` on Arch. If you use a virtual environment, install
`prompt_toolkit` there and launch the panel with that Python on `PATH`.
No agent framework or cloud account required for local models.

## Provider configuration

| Provider | `base_url` | Example `model` |
|---|---|---|
| Ollama | `http://localhost:11434/v1` | `llama3.2` |
| OpenAI | `https://api.openai.com/v1` | `gpt-4.1-mini` |
| OpenRouter | `https://openrouter.ai/api/v1` | `openai/gpt-4.1-mini` |

For Claude models, use a compatible gateway such as OpenRouter. Manage saved
profiles with `/connect` in the panel or `~/.local/bin/sway-ask-chat --setup`
in a terminal. Model availability and permissions depend on your provider.
There is no automatic provider fallback.
Hosted providers use API keys; signing in to ChatGPT or another provider's
consumer app is not supported.

See [provider configuration](docs/providers.md) for profile files, environment
keys, legacy migration, and custom reasoning payloads.

## Chat commands

Type `/` at the start of the prompt to open the command dropdown. Keep typing to
filter, use Up/Down to highlight, and press Enter to run the selected command.
Use Tab instead to insert it without running it. Escape dismisses the dropdown.

- `/system-prompt Be brief. Use short bullet points.` saves reply instructions to the current profile.
- `/system-prompt` opens the current instructions for editing. Press Ctrl+C to cancel.
- `/system-prompt --clear` removes the saved instructions.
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

Commands are handled locally, not sent as user messages. Saved instructions are
sent as a system message on each subsequent request. They guide the model but
don't guarantee its behavior.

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

Remove `~/.local/bin/sway-ask`, `~/.local/bin/sway-ask-chat`, and
`~/.local/bin/sway-ask-kwin`, plus any desktop shortcut you created. On Sway, remove the two
Sway config lines you added above and run `swaymsg reload`. If you also want
to remove saved profiles and any legacy credentials, delete the `sway-ask`
directory under `${XDG_CONFIG_HOME:-$HOME/.config}`.

## Development

See [development notes](docs/development.md) for internals, troubleshooting,
test commands, and how to regenerate the demos.

## License

MIT
