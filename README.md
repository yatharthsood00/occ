# occ — Use Claude Code with your OpenCode Go subscription

`occ` bridges Claude Code to your OpenCode Go subscription so you can use
DeepSeek, Qwen, MiniMax, GLM, Kimi, MiMo, and Hy3 through the subscription you
already pay for. No separate API keys needed.

> **This project was entirely vibecoded.**

## How it works

Claude Code speaks the [Anthropic Messages API](https://docs.anthropic.com/en/api/messages).
OpenCode Go serves models through two protocol flavors:

- **Anthropic-native** (`/v1/messages`): MiniMax, Qwen — forwarded directly
- **OpenAI-compatible** (`/v1/chat/completions`): DeepSeek, GLM, Kimi, MiMo, Hy3 — translated on the fly

A local proxy (`proxy.py`) runs on `localhost:8090` as a systemd user service.
It intercepts `GET /v1/models` (returning Anthropic-format model listings that
Claude Code requires for validation) and routes POST requests to the correct
upstream with full format translation where needed:

- **Anthropic-native models**: requests pass through unchanged to `/v1/messages`
- **OpenAI-native models**: requests are translated — Anthropic message format →
  OpenAI chat completions format, including tool schema conversion. The response
  (including DeepSeek's `reasoning_content` → Anthropic `thinking` blocks) is
  translated back before returning to Claude Code.

## Install

```bash
git clone <repo-url> occ && cd occ
./install.sh
```

The installer will prompt for your OpenCode Go API key (get it from
[opencode.ai/auth](https://opencode.ai/auth)), set up a systemd user service,
and start the proxy. Make sure `~/.local/bin` is on your `PATH`:

```bash
export PATH="$HOME/.local/bin:$PATH"
```

## Usage

### Launch Claude Code

```bash
occ deepseek-v4-pro       # DeepSeek V4 Pro (default, reasoning model)
occ deepseek-v4-flash     # DeepSeek V4 Flash
occ minimax-m3            # MiniMax M3
occ minimax-m2.7          # MiniMax M2.7
occ minimax-m2.5          # MiniMax M2.5
occ qwen3.7-plus          # Qwen 3.7 Plus
occ qwen3.6-plus          # Qwen 3.6 Plus
occ qwen3.5-plus          # Qwen 3.5 Plus
occ glm-5.2               # GLM 5.2
occ glm-5.1               # GLM 5.1
occ glm-5                 # GLM 5
occ kimi-k2.7-code        # Kimi K2.7 Code
occ kimi-k2.6             # Kimi K2.6
occ kimi-k2.5             # Kimi K2.5
occ mimo-v2.5             # MiMo V2.5
occ mimo-v2.5-pro         # MiMo V2.5 Pro
occ mimo-v2-pro           # MiMo V2 Pro
occ mimo-v2-omni          # MiMo V2 Omni
occ hy3-preview           # Hy3 Preview
```

If you omit the model name, `deepseek-v4-pro` is used as default.

### One-shot prompts

```bash
occ deepseek-v4-pro -p "explain this function"
occ glm-5.2 -p "refactor src/utils.ts"
```

Any arguments after the model name are passed directly to `claude`.

### Managing the API key

```bash
occ key                  # show current key
occ key sk-YOUR-KEY      # set or replace the key
```

### Service management

```bash
occ status               # health check (proxy, key, service)
occ service status       # systemd service status
occ service restart      # restart the proxy
```

## Uninstall

```bash
./uninstall.sh
```

Removes the launcher, proxy, systemd service, and all config files.

## Supported models

**Protocol: Anthropic-native `/v1/messages`** (forwarded directly)

| Model            | Notes                    |
| ---------------- | ------------------------ |
| minimax-m3       | Reliable, default        |
| minimax-m2.7     |                          |
| minimax-m2.5     |                          |
| qwen3.7-max      | Often "unavailable"      |
| qwen3.7-plus     | Thinking blocks          |
| qwen3.6-plus     | Thinking blocks          |
| qwen3.5-plus     | Thinking blocks          |

**Protocol: OpenAI `/v1/chat/completions`** (translated)

| Model             | Notes                      |
| ----------------- | -------------------------- |
| deepseek-v4-pro   | Reasoning model, default   |
| deepseek-v4-flash | Fast reasoning model       |
| glm-5.2           |                            |
| glm-5.1           |                            |
| glm-5             |                            |
| kimi-k2.7-code    |                            |
| kimi-k2.6         |                            |
| kimi-k2.5         |                            |
| mimo-v2.5         |                            |
| mimo-v2.5-pro     |                            |
| mimo-v2-pro       |                            |
| mimo-v2-omni      |                            |
| hy3-preview       |                            |

## Troubleshooting

**"No API key"**

```bash
occ key sk-YOUR-OPENCODE-GO-KEY
```

**"There's an issue with the selected model"**

The proxy isn't running. Start it:

```bash
occ service restart
```

**Proxy won't start (port in use)**

```bash
lsof -ti:8090 | xargs kill
occ service restart
```
