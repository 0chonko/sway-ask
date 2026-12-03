# Sway Ask usage guide

[Back to the README](../README.md)

## Install options

The installer puts the launchers in `~/.local/bin` and reports missing
dependencies. Omit `--bind` to leave your desktop config untouched. Pass
`--install-deps` to install missing packages with `apt`, `dnf`, or `pacman`;
it prompts for `sudo` only if packages are missing.

Set `SWAY_ASK_REF` to a branch, tag, or commit to pin the download:

```bash
curl -fsSL https://raw.githubusercontent.com/0chonko/sway-ask/main/install.sh | SWAY_ASK_REF=v0.1.0 bash
```

Already have the source? Install from it:

```bash
git clone https://github.com/0chonko/sway-ask.git
cd sway-ask
bash install.sh
```

## Bind the shortcut manually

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

## First launch

Press <kbd>Super</kbd>+<kbd>O</kbd>.
Select a provider with the arrow keys and Enter, confirm its endpoint, and
enter a model ID. Enter an API key if the endpoint requires one, then press
Enter at the reasoning prompt to use the default. Try
`Undo my last unpushed commit but keep changes staged?`

## Make it yours

| Switch saved profiles | Tune the active chat |
|---|---|
| ![The profile picker switches from Qwen3 Coder on OpenRouter to Qwen3 8B on Ollama.](profiles.gif) | ![The Research profile uses Qwen3.5 to diagnose why a script fails from a Sway keybind.](reasoning.gif) |
| `/connect` switches from hosted **Qwen3 Coder** to local **Qwen3 8B**, endpoint and model together. | `/reasoning` turns on reasoning for the current chat, here with **Qwen3.5 397B** in the Research profile. |

Add or edit profiles from `/connect`. Each profile keeps its own endpoint,
model, and optional credentials and reply instructions. For shorter answers
in the active profile, try `/system-prompt Be brief.`

## Dependency notes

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

See [provider configuration](providers.md) for profile files, environment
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
[explicit reasoning preset](providers.md#reasoning-controls).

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
environment as described in [provider configuration](providers.md). Don't share that file or commit secrets.
The configured provider's data policies still apply.

Chat uses non-streaming requests with a 180-second network timeout and requires
text responses from `/chat/completions`. Agent and tool calls are not supported.

## Remove desktop bindings and settings

After [removing the binaries](../README.md#uninstall), remove the desktop binding:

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
[development notes](development.md). For launcher or placement changes,
run the desktop UI tests too.
