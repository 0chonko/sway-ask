# Provider configuration

## Profiles and credentials

Sway Ask reads `profiles.json` under `$XDG_CONFIG_HOME/sway-ask` (default:
`~/.config/sway-ask`). The file contains `active` (a profile name) and `profiles`
(a map keyed by profile name). Each profile requires `base_url` and `model`.
Optional fields include `provider`, `system_prompt`, `reasoning_control`, and
the credential pair `api_key` / `key_base_url`. Saves atomically replace the
file with an owner-only file. Keys are stored as plaintext; don't share it.

If `profiles.json` is absent, Sway Ask reads the legacy
[`config.toml`](../config.example.toml), optionally with a `credentials.json`
object mapping normalized base URLs to keys. A key in `config.toml` itself is
ignored. The first profile save makes `profiles.json` authoritative and leaves
legacy files untouched. Clearing a migrated key doesn't remove the legacy
copy; delete `credentials.json` separately if you no longer want it.

The base URL includes the provider's API prefix (often `/v1`), but not
`/chat/completions`. HTTPS is required except for `http://localhost`,
`http://127.0.0.1`, and `http://[::1]`. Whitespace at the ends and trailing
slashes are stripped; the rest of the normalized URL must match exactly for
a key to be used. `SWAY_ASK_API_KEY` takes precedence over a saved key only
when `SWAY_ASK_API_KEY_BASE_URL` matches. The bearer header is not forwarded
on redirects. Editing the endpoint clears the saved key unless you supply
one for the new URL.

To try an environment key without saving it in shell history, use your own
profile's URL in place of `https://api.openai.com/v1`:

```bash
read -rsp 'API key: ' SWAY_ASK_API_KEY; echo; SWAY_ASK_API_KEY="$SWAY_ASK_API_KEY" SWAY_ASK_API_KEY_BASE_URL=https://api.openai.com/v1 ~/.local/bin/sway-ask-chat; unset SWAY_ASK_API_KEY
```

For the hotkey, make both variables available in the Sway session environment.
`sway-ask-chat` also runs without Sway or foot. Native provider APIs that don't
implement Chat Completions (such as Anthropic Messages) need a compatible gateway.

## Reasoning controls

- **Auto (blank):** OpenRouter uses `reasoning`; OpenAI and Groq's
  `qwen/qwen3.8-27b` use `reasoning_effort`. No field is sent until the user
  toggles it. Automatic toggles consult OpenRouter's public catalog and leave
  the setting unchanged if support is unknown or absent, the requested
  effort isn't advertised, or reasoning is mandatory and the user asks to turn it off.
- **Explicit preset:** `reasoning`, `reasoning_effort`, `thinking`, or
  `chat_template_kwargs`. An explicit control sends its `disable` payload
  until toggled on and bypasses the catalog gate. Pick one only if the
  endpoint and model accept both payloads.
- **`none`:** Don't send a reasoning field; disable the local toggle.
- **Custom:** Supply `enable` and `disable` objects in the profile's JSON,
  or put the equivalent in legacy `config.toml` before the first profile save:

  ```toml
  reasoning_control = { enable = { enable_thinking = true }, disable = { enable_thinking = false } }
  ```

  These fields are merged into the request body; the chat's `model` and
  `messages` take precedence. See [example payloads](../reasoning-controls.example.toml),
  which are reference only and aren't loaded by the app.

`/reasoning check` fetches the catalog without credentials and matches the
model locally. It reports `unknown` when the catalog is unavailable or
doesn't describe the model's capability. Catalog metadata doesn't guarantee
that a different endpoint honors the same fields.

`/model` keeps explicit settings per model within a profile in
`model_reasoning_controls`; changing the endpoint clears those mappings.
The session toggle itself is not saved. A successful profile or model switch
starts a fresh chat using that profile's default system prompt.
