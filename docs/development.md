# Development

## Runtime

- [`install.sh`](../install.sh) installs the launchers and KWin helper to `~/.local/bin`.
  Run it from a checkout or unpacked source archive. When run via stdin, it
  downloads `main` unless `SWAY_ASK_REF` names another branch, tag, or commit.
  It prints Sway rules but doesn't edit them or seed provider configuration.
- [`bin/sway-ask`](../bin/sway-ask) serializes hotkey invocations with `flock`
  on `sway-ask.lock` in the session runtime directory. An existing window with
  app ID `sway-ask` is closed even when it isn't focused. Otherwise the launcher
  opens foot in Sway's scratchpad, then unstages and positions it in one IPC command.
  The foot child doesn't inherit the lock.
- Placement uses Sway's logical output geometry. The panel is 520 units wide
  and 40% of the output height (at least 240, bounded by the output). It slides
  to the right edge, centered vertically on the focused window if there is one,
  or the output otherwise. Its vertical position is clamped to the output.
- [`bin/sway-ask-chat`](../bin/sway-ask-chat) owns the terminal UI, profiles, and
  HTTP requests. It uses `prompt_toolkit` only when both stdin and stdout are
  terminals; piped input uses the plain prompt and requires an existing profile.
  Chat sends a non-streaming `POST /chat/completions`; `/model` optionally
  fetches `GET /models` with a five-second timeout and falls back to manual entry.
  Only nonempty text in the first choice is used. Replies have terminal control
  characters stripped before display, and failed turns are not added to history.

If the hotkey doesn't open the panel, run `sway-ask` in a terminal inside Sway
to see launcher errors, or run `sway-ask-chat` by itself to isolate provider
and configuration errors. Check the `base_url` and model ID first if HTTP
requests fail; see [provider configuration](providers.md) for key matching.

## Tests

```bash
bash -n bin/sway-ask && bash -n install.sh
python3 -m unittest discover -s tests -v
bash tests/sway/run.sh        # network-disabled Docker container
bash tests/sway/run.sh --local
```

The standard suite covers installer and launcher contracts, profile and
request behavior, and the interactive terminal via a PTY. The Sway suite
drives the installed hotkey and terminal through `wtype` and checks focus,
placement (including a scaled secondary output), exit keys, and chat reset.
GitHub Actions runs both suites.

The local UI suite needs a non-root user, `sway`, `foot`, `jq`, `flock`,
Python with `prompt_toolkit`, `wtype`, `grim`, and a monospace font. It
starts isolated headless sessions and uses a loopback chat stub, not your
desktop or provider. Failed UI tests save compositor logs and, when possible,
screenshots under `sway-test-artifacts/` (override with `SWAY_TEST_ARTIFACTS`).
Before tagging a release, also check placement on a scaled physical output.

## Desktop labs

Run the smoke tests in disposable, network-disabled containers:

```bash
bash tests/desktops/lab.sh test sway
bash tests/desktops/lab.sh test hyprland
bash tests/desktops/lab.sh test plasma
```

The tests check focus, right-edge placement, a prompt against a loopback stub,
and toggle/reopen using the configured shortcut. Failure logs go to
`sway-test-artifacts/`. These checks supplement the existing Sway UI suite.

Hyprland needs a DRM render node (`SWAY_ASK_LAB_RENDER_NODE`, default
`/dev/dri/renderD128`). GitHub Actions runs the Sway and Plasma labs on standard
runners. Set the repository variable `SWAY_ASK_HYPRLAND_RUNNER` to a
GitHub-hosted runner with a render node to enable the Hyprland job.

Use `bash tests/desktops/lab.sh start sway` for a persistent lab, `shell sway`
to enter it, and `stop sway` to shut it down without deleting its test home.
Replace `sway` with `hyprland` or `plasma` as needed. The checkout is mounted
read-only at `/src`; run `bash /src/install.sh` inside the lab to reinstall.
To pick up changes to the lab image, stop and remove the old container before
starting it again.

## Record the demos

With the local UI test dependencies, `swaybg`, Waybar, and FFmpeg installed, run from
the repo root:

```bash
python3 -m tests.sway.record_demo
```

The recorder uses the same headless Sway fixture, fake profiles, and local
stub. It overwrites `docs/sway-desktop.gif`, `docs/reasoning-mode.gif`, and `docs/profile-switching.gif`
without using real credentials or capturing your desktop.

The first demo records the full Sway output; the feature demos frame the chat
panel and the surrounding wallpaper. The floating bar is inspired by
[Catppuccin Waybar](https://github.com/catppuccin/waybar), and the wallpaper
source is in [`tests/sway/demo-wallpaper.svg`](../tests/sway/demo-wallpaper.svg).
