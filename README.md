# Sway Ask

**Ask AI without leaving your Wayland workspace.**

Tired of riding shotgun while an agent does the work? Sway Ask gives you a
second opinion, not an autopilot. Get unstuck, make the call yourself, and
keep getting better at your craft—all while keeping that focus locked in.

Committed a WIP too early? Press <kbd>Super</kbd>+<kbd>O</kbd>,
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
curl -fsSL https://raw.githubusercontent.com/0chonko/sway-ask/main/install.sh | bash
```

One command, no `sudo`. It downloads the latest source, installs `sway-ask`,
`sway-ask-chat`, and the KWin helper to `~/.local/bin`, checks for missing
runtime dependencies, and prints the Sway rules to paste. It never edits your
desktop config or touches provider settings unless you pass `--bind` (and
`--install-deps` to install missing packages via `apt`, `dnf`, or `pacman`):

```bash
curl -fsSL https://raw.githubusercontent.com/0chonko/sway-ask/main/install.sh | bash -s -- --bind --install-deps
```

`--bind` detects Sway, Hyprland, or Plasma Wayland and adds the default
<kbd>Super</kbd>+<kbd>O</kbd> shortcut automatically (on Plasma, log out and
back in to activate the new shortcut). `--install-deps` is optional and prompts
for `sudo` only if packages are missing.

<details>
<summary>Pin a version or install from a checkout</summary>

Set `SWAY_ASK_REF` to a branch, tag, or commit to pin the download:

```bash
curl -fsSL https://raw.githubusercontent.com/0chonko/sway-ask/main/install.sh | SWAY_ASK_REF=<branch|tag|commit> bash
```

Already have the source? Install from it:

```bash
git clone https://github.com/0chonko/sway-ask.git
cd sway-ask
bash install.sh
```

</details>

### 2. Bind the hotkey

Skip this step if you installed with `--bind`. `Super+O` is unused by default on
Sway, Hyprland, and Plasma Wayland.

On **Hyprland** (tested on 0.57), install `jq` and add this to your Lua config:

```lua
hl.bind("SUPER + O", hl.dsp.exec_cmd(os.getenv("HOME") .. "/.local/bin/sway-ask"))
```

On **Plasma Wayland**, install the Python `dbus` and GObject bindings for `python3`
(e.g. `python3-dbus` and `python3-gi` on Debian). In System Settings → Keyboard →
Shortcuts, add a command for `~/.local/bin/sway-ask` using its absolute path and
bind it to <kbd>Meta</kbd>+<kbd>O</kbd>.

On **Sway**, install `jq`, add this to `~/.config/sway/config` (or the Sway
config you use), and run `swaymsg reload`:

```text
for_window [app_id="sway-ask"] floating enable, border pixel 2, move scratchpad
bindsym $mod+o exec $HOME/.local/bin/sway-ask
```

<details>
<summary>Use a different shortcut</summary>

The shortcut is set in your desktop config, not in Sway Ask's settings.
Change `$mod+o`, `SUPER + O`, or `Meta+O` to any unused shortcut, for example
`$mod+F12`. The same shortcut opens and closes the panel. On Sway, `$mod` is
usually Super; keep the `for_window` rule unchanged (it hides the panel until
the slide-in starts) and run `swaymsg reload`.

</details>

### 3. Ask something

Press <kbd>Super</kbd>+<kbd>O</kbd>.
Select a provider with the arrow keys and Enter, confirm its endpoint, and
enter a model ID. Enter an API key if the endpoint requires one, then press
Enter at the reasoning prompt to use the default. Try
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
  and press Enter to select. `/connect OpenRouter` switches directly to OpenRouter if saved.
- `/connect --add Ollama` adds a profile without overwriting OpenRouter. `/connect --edit [name]`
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

Chat requests send the model ID, the current conversation (including any system
prompt), any configured reasoning options, and an API key if set. No clipboard
access, selected-text capture, command execution, or on-disk conversation history.
Replies are not copied automatically.
Chat closes and history resets when you toggle the panel off.

Remote endpoints require HTTPS. Plain HTTP is allowed only on loopback.
API keys can be saved in the owner-only profile file or supplied via the
environment as described in [provider configuration](docs/providers.md). Don't share that file or commit secrets.
The configured provider's data policies still apply.

Chat uses non-streaming requests with a 180-second network timeout and requires
text responses from `/chat/completions`. Agent and tool calls are not supported.

## Uninstall

Remove the binaries:

```bash
rm -f ~/.local/bin/sway-ask ~/.local/bin/sway-ask-chat ~/.local/bin/sway-ask-kwin
```

Remove the desktop binding you created:

- **Plasma Wayland**:
  ```bash
  rm -f ~/.local/share/applications/sway-ask.desktop
  kwriteconfig6 --file ~/.config/kglobalshortcutsrc --group services --group sway-ask.desktop --key _launch --delete
  ```
- **Hyprland**: remove the `sway-ask` line from `~/.config/hypr/hyprland.lua` (or `~/.config/hypr/conf/keybindings/default.lua`) and run `hyprctl reload`.
- **Sway**: remove the `for_window` and `bindsym` lines from `~/.config/sway/config` and run `swaymsg reload`.

To also remove saved profiles and any legacy credentials:

```bash
rm -rf "${XDG_CONFIG_HOME:-$HOME/.config}/sway-ask"
```

## Contributing

[Bug reports](https://github.com/0chonko/sway-ask/issues) and pull requests
are welcome. For bugs, include your distro,
compositor (Sway, Hyprland, or Plasma) and foot versions, and steps to reproduce. Remove API keys and private
conversation text from any logs or screenshots you share.

Before opening a pull request, run the standard test suite from the
[development notes](docs/development.md). For launcher or placement changes,
run the desktop UI tests too.

## License

MIT
