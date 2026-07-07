# occ — Use Claude Code with your OpenCode Go subscription

`occ` bridges Claude Code to your OpenCode Go subscription so you can use
Qwen, MiniMax, and other models through the subscription you already pay for.
No separate API keys needed.

## NOTE FROM HUMAN: ENTIRELY VIBECODED PROJECT, YOU HAVE BEEN WARNED. IT DOES WORK FOR ME!

## How it works

Claude Code speaks the [Anthropic Messages API](https://docs.anthropic.com/en/api/messages).
OpenCode Go serves most models through OpenAI-compatible endpoints, but a handful
use Anthropic-compatible `/v1/messages` endpoints.

A local proxy (`proxy.py`) runs on `localhost:8090` and handles the difference:
it intercepts `GET /v1/models` (returning Anthropic-format model listings that
Claude Code requires) and transparently forwards all `/v1/messages` requests to
the real OpenCode Go gateway. The proxy runs as a systemd user service so it
starts on login and survives reboots.

## Install

```bash
git clone <repo-url> occ && cd occ
./install.sh
```

The installer will prompt for your OpenCode Go API key (get it from
[opencode.ai/auth](https://opencode.ai/auth)), set up a systemd user service, and
start the proxy.

Make sure `~/.local/bin` is on your `PATH`:

```bash
export PATH="$HOME/.local/bin:$PATH"
```

## Usage

### Launch Claude Code

```bash
occ minimax-m3           # MiniMax M3 (default, most reliable)
occ minimax-m2.7         # MiniMax M2.7
occ minimax-m2.5         # MiniMax M2.5
occ qwen3.7-plus         # Qwen 3.7 Plus
occ qwen3.6-plus         # Qwen 3.6 Plus
occ qwen3.5-plus         # Qwen 3.5 Plus
```

If you omit the model name, `minimax-m3` is used as default.

### One-shot prompts

```bash
occ minimax-m3 -p "explain this function"
occ qwen3.7-plus -p "refactor src/utils.ts"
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
occ service stop         # stop the proxy
occ service enable       # enable autostart on login
```

## Uninstall

```bash
./uninstall.sh
```

This removes the launcher, proxy, systemd service, and all config files.

## Supported models

| Model            | Availability  | Notes                    |
| ---------------- | ------------- | ------------------------ |
| minimax-m3       | Reliable      | Default, best uptime     |
| minimax-m2.7     | Reliable      |                          |
| minimax-m2.5     | Reliable      |                          |
| qwen3.7-plus     | Works         | Thinking blocks included |
| qwen3.6-plus     | Works         | Thinking blocks included |
| qwen3.5-plus     | Works         | Thinking blocks included |
| qwen3.7-max      | Flaky         | Often "unavailable" from upstream |

OpenCode Go's DeepSeek, GLM, Kimi, and MiMo models use OpenAI-compatible
endpoints only and cannot work with Claude Code. Qwen 3.7 Plus and MiniMax
models are the ones served through Anthropic-compatible `/v1/messages`.

## Troubleshooting

**"No API key"**

Set your key: `occ key sk-YOUR-OPENCODE-GO-KEY`

**"There's an issue with the selected model"**

The proxy isn't running. Start it:

```bash
occ service restart
```

Or check its status:

```bash
occ status
```

**Model returns "temporarily unavailable"**

The upstream provider for that model is down. Try a different model:

```bash
occ minimax-m3
```

**Proxy won't start (port in use)**

```bash
lsof -ti:8090 | xargs kill
occ service restart
```
