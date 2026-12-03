# Sway Ask

Toggle an AI chat panel on your focused monitor without leaving your Wayland workspace. Use Ollama locally or connect to a hosted OpenAI-compatible endpoint.

![Sway Ask answers a Git question beside the terminal.](docs/demo.gif)

*Demo replies are simulated.*

## Install

```bash
curl -fsSL https://raw.githubusercontent.com/0chonko/sway-ask/main/install.sh | bash -s -- --bind
```

Press **Super+O** (**Meta+O** on Plasma) and choose a provider and model. On Plasma, log out and back in first. Add `--install-deps` to install missing packages, or omit `--bind` to [set your own shortcut](docs/usage.md#bind-the-shortcut-manually).

## Dependencies

- Sway or Hyprland with `jq`, or Plasma Wayland with Python D-Bus and GObject bindings
- foot, Bash, `flock` (util-linux), Python 3.11+, and `prompt_toolkit` 3.x
- An OpenAI-compatible chat completions endpoint and model
- Optional: [Glow](https://github.com/charmbracelet/glow) for Markdown rendering

## Main functions

- **Super+O** opens or closes the panel. Closing clears the chat.
- **`/connect`** switches saved provider profiles; **`/model`** switches models.
- **`/reasoning`** toggles reasoning where supported; **`/system-prompt`** sets reply instructions.

## Uninstall

```bash
rm -f ~/.local/bin/sway-ask ~/.local/bin/sway-ask-chat ~/.local/bin/sway-ask-kwin
```

Then [remove your desktop shortcut and, optionally, saved profiles](docs/usage.md#remove-desktop-bindings-and-settings).

[Usage guide](docs/usage.md) · [Provider settings](docs/providers.md) · [Development](docs/development.md) · [MIT license](LICENSE)
