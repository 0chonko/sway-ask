# Development

## Runtime

- [`install.sh`](../install.sh) installs the two launchers to `~/.local/bin`.
  When run from stdin it downloads the archive selected by `SWAY_ASK_REF`.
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

## Record the demos

With the local UI test dependencies, `swaybg`, and FFmpeg installed, run from
the repo root:

```bash
python3 -m tests.sway.record_demo
```

The recorder uses the same headless Sway fixture, fake profiles, and local
stub. It overwrites `docs/demo.gif`, `docs/reasoning.gif`, and `docs/profiles.gif`
without using real credentials or capturing your desktop.
