# Sway Ask

**One hotkey. A quick answer. Back to work.**

Agents are great when you want to hand off a task. But if you hand off every
little fix, it’s easy to ship more and still find yourself asking the same
question a week later. Sometimes the part you’re skipping is the part you
wanted to learn.

Sway Ask brings back the good old copy-paste workflow: ask for a hint or a
snippet, read it, copy the bit you need, and make the change yourself. You
see where it goes, what it changes, and whether it works. That small bit of
hands-on effort is what gives the answer a chance to stick.

![A full Sway desktop with a floating Waybar and pastel moonrise wallpaper. Sway Ask slides in beside a Git terminal and shows how to undo a commit.](docs/sway-desktop.gif)

### Simple on purpose

When you’re halfway through debugging, you’re already holding a few things
in your head: what you tried, what changed, and what you want to test next.
Opening a browser or switching to an agent session for one forgotten Git
command can be enough to lose your place.

Press **Super+O** to ask right beside your terminal or editor. Press it again
to close the panel. Your work is still right there, and you decide what to
do next.

### Keep reasoning off for quick questions

For the fastest replies, leave reasoning off. Common Git commands, shell
syntax, and familiar errors are the sort of things models already learned
from training on material from the web and other sources. That knowledge is
baked into the model’s weights, so for a quick hint you usually don’t need
to wait for extended reasoning.

When you hit a bug that’s worth thinking through, turn on `/reasoning` for
that chat.

**Sway · Hyprland · Plasma Wayland**

Run it with **Ollama** or bring your own **OpenAI-compatible endpoint**.

## See it in action

**Switch from hosted to local.** `/connect` switches your model and endpoint together.

![Switching from an OpenRouter profile to a local Ollama model on Sway.](docs/profile-switching.gif)

**Think through a tricky bug.** `/reasoning` turns on deeper reasoning for the current chat, when supported.

![Turning on reasoning to debug a script that fails from a Sway keybind.](docs/reasoning-mode.gif)

<details>
<summary><strong>Install and try it</strong></summary>

You’ll need foot, Bash, `flock`, Python 3.11+, and `prompt_toolkit` 3.x.
Sway and Hyprland also need `jq`; Plasma needs the Python D-Bus and GObject bindings.

```sh
curl -fsSL https://raw.githubusercontent.com/0chonko/sway-ask/main/install.sh | bash -s -- --bind
```

Add `--install-deps` to have the installer offer to install missing packages
on supported distros. Omit `--bind` to set the shortcut yourself. On Plasma,
log out and back in after installing with `--bind`.

1. Press **Super+O**.
2. Choose a provider, confirm its endpoint, and enter a model ID.
3. Try: “How do I undo my last unpushed commit without unstaging my changes?”

</details>

<details>
<summary><strong>Set the shortcut yourself</strong></summary>

**Sway:** Add this to your config and run `swaymsg reload`:

```text
for_window [app_id="sway-ask"] floating enable, border pixel 2, move scratchpad
bindsym $mod+o exec $HOME/.local/bin/sway-ask
```

**Hyprland:** Add this to `hyprland.lua`:

```lua
hl.bind("SUPER + O", hl.dsp.exec_cmd(os.getenv("HOME") .. "/.local/bin/sway-ask"))
```

**Plasma Wayland:** In **System Settings → Keyboard → Shortcuts**, add a
command using the absolute path to `~/.local/bin/sway-ask` and bind it to
**Meta+O**.

</details>

<details>
<summary><strong>Models, profiles, and chat commands</strong></summary>

- `/connect` adds, edits, or switches provider profiles.
- `/model` switches the model.
- `/system-prompt` edits the current profile’s reply instructions.
- `/reasoning` toggles reasoning where supported.

See [provider setup](docs/providers.md) for endpoints, API keys, and model settings.
Closing the panel clears the current chat.

</details>

<details>
<summary><strong>Uninstall</strong></summary>

Remove the installed commands:

```sh
rm -f ~/.local/bin/sway-ask ~/.local/bin/sway-ask-chat ~/.local/bin/sway-ask-kwin
```

Remove the shortcut from your desktop settings. On Sway, also remove the
`for_window` rule and reload your config. If the Plasma installer created
`~/.local/share/applications/sway-ask.desktop`, remove that file too.

Saved profiles are kept in `${XDG_CONFIG_HOME:-$HOME/.config}/sway-ask`.
Delete that directory only if you also want to remove your settings and
any credentials saved there.

</details>

[Report a bug](https://github.com/0chonko/sway-ask/issues) · [Contributing](docs/development.md) · MIT
