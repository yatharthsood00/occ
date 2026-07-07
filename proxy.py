#!/usr/bin/env python3
"""occ proxy — bridges Claude Code (Anthropic API) to OpenCode Go.

Route handling:
  Anthropic-native models (minimax, qwen) → direct forward to /v1/messages
  OpenAI-native models (deepseek, glm, kimi, mimo) → translate to/from
    /v1/chat/completions. For streaming requests, buffers the stream and
    returns a complete non-streaming Anthropic response.
"""
import sys, os, json, uuid
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
import urllib.request, ssl

sys.stdout.reconfigure(line_buffering=True)

arg = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("OPENCODE_GO_KEY", "")
if not arg:
    sys.exit("Usage: proxy.py API_KEY_OR_PATH_TO_KEY_FILE")
KEY = arg
if not arg.startswith("sk-") and os.path.isfile(arg):
    KEY = open(arg).read().strip()

UPSTREAM = "https://opencode.ai/zen/go"
CTX = ssl.create_default_context()

ANTHROPIC_MODELS = {
    "minimax-m3", "minimax-m2.7", "minimax-m2.5",
    "qwen3.7-max", "qwen3.7-plus", "qwen3.6-plus", "qwen3.5-plus",
}

OPENAI_MODELS = {
    "deepseek-v4-pro", "deepseek-v4-flash",
    "glm-5.2", "glm-5.1", "glm-5",
    "kimi-k2.7-code", "kimi-k2.6", "kimi-k2.5",
    "mimo-v2.5", "mimo-v2.5-pro", "mimo-v2-pro", "mimo-v2-omni",
    "hy3-preview",
}

ALL_MODELS = sorted(ANTHROPIC_MODELS | OPENAI_MODELS)

MODELS_RESP = json.dumps({
    "data": [{"id": m, "type": "model", "created_at": "2025-01-01T00:00:00Z",
              "display_name": m} for m in ALL_MODELS],
    "has_more": False, "first_id": ALL_MODELS[0], "last_id": ALL_MODELS[-1],
}).encode()


def anthropic_to_openai(body: dict) -> dict:
    """Anthropic Messages → OpenAI Chat Completions."""
    msgs = []
    system = body.get("system")
    if system:
        if isinstance(system, str):
            msgs.append({"role": "system", "content": system})
        elif isinstance(system, list):
            parts = []
            for p in system:
                if isinstance(p, dict) and p.get("type") == "text":
                    parts.append(p.get("text", ""))
                elif isinstance(p, str):
                    parts.append(p)
            msgs.append({"role": "system", "content": "\n".join(parts)})

    for m in body.get("messages", []):
        role = m.get("role", "user")
        content = m.get("content", "")
        if isinstance(content, list):
            parts = []
            for p in content:
                if isinstance(p, dict):
                    t = p.get("type", "")
                    if t == "text":
                        parts.append(p.get("text", ""))
                    elif t == "tool_use":
                        parts.append(f"[tool_use name={p.get('name','')}]")
                    elif t == "tool_result":
                        parts.append(f"[tool_result: {str(p.get('content',''))[:500]}]")
                else:
                    parts.append(str(p))
            content = "\n".join(parts)
        msgs.append({"role": role, "content": content or ""})

    req = {
        "model": body.get("model", ""),
        "messages": msgs,
        "max_tokens": body.get("max_tokens", 4096),
    }
    if "temperature" in body:
        req["temperature"] = body["temperature"]
    if "top_p" in body:
        req["top_p"] = body["top_p"]
    if body.get("stop_sequences"):
        req["stop"] = body["stop_sequences"]

    # Translate tools: Anthropic → OpenAI format
    if body.get("tools"):
        oai_tools = []
        for t in body["tools"]:
            fn = {"name": t.get("name", ""),
                  "description": t.get("description", "")}
            if "input_schema" in t:
                fn["parameters"] = t["input_schema"]
            oai_tools.append({"type": "function", "function": fn})
        req["tools"] = oai_tools
        tc = body.get("tool_choice", {})
        if isinstance(tc, dict):
            ttype = tc.get("type", "auto")
            if ttype == "any":
                req["tool_choice"] = "required"
            elif ttype == "tool" and "name" in tc:
                req["tool_choice"] = {"type": "function",
                                      "function": {"name": tc["name"]}}
            else:
                req["tool_choice"] = "auto"
        else:
            req["tool_choice"] = tc

    return req


def call_openai(req_body: dict) -> dict:
    """Send request to OpenAI endpoint, return the full response dict (handles
    both streaming and non-streaming)."""
    body = json.dumps(req_body).encode()
    req = urllib.request.Request(UPSTREAM + "/v1/chat/completions",
                                 data=body, method="POST")
    req.add_header("User-Agent", "occ-proxy/1.0")
    req.add_header("Authorization", f"Bearer {KEY}")
    req.add_header("content-type", "application/json; charset=utf-8")

    resp = urllib.request.urlopen(req, timeout=300, context=CTX)
    raw = resp.read().decode()

    # Non-streaming response (JSON object)
    if raw.strip().startswith("{"):
        return json.loads(raw)

    # Streaming response (SSE)
    chunks = []
    for line in raw.split("\n"):
        line = line.strip()
        if line.startswith("data: ") and line[6:] != "[DONE]":
            try:
                chunks.append(json.loads(line[6:]))
            except json.JSONDecodeError:
                pass

    if not chunks:
        return {"choices": [{"message": {"content": "", "reasoning_content": ""},
                             "finish_reason": "stop"}]}

    reasoning_parts = []
    text_parts = []
    tool_call_map = {}
    finish = "stop"
    usage = {"prompt_tokens": 0, "completion_tokens": 0}

    for chunk in chunks:
        choice = chunk.get("choices", [{}])[0]
        delta = choice.get("delta", {})
        reasoning_parts.append(delta.get("reasoning_content", ""))
        text_parts.append(delta.get("content", ""))
        for tc in delta.get("tool_calls", []):
            idx = tc.get("index", 0)
            if idx not in tool_call_map:
                tool_call_map[idx] = {"name": "", "arguments": ""}
            if tc.get("function"):
                fn = tc["function"]
                tool_call_map[idx]["name"] += fn.get("name", "")
                tool_call_map[idx]["arguments"] += fn.get("arguments", "")
        if choice.get("finish_reason"):
            finish = choice["finish_reason"]
        u = chunk.get("usage") or {}
        if u.get("prompt_tokens"):
            usage = u

    msg = {"role": "assistant",
           "content": "".join(text_parts) or None,
           "reasoning_content": "".join(reasoning_parts) or None}
    if tool_call_map:
        msg["tool_calls"] = [{"index": i, "function": v}
                             for i, v in sorted(tool_call_map.items())]

    return {
        "id": f"chatcmpl-{uuid.uuid4().hex[:24]}",
        "object": "chat.completion",
        "model": req_body.get("model", ""),
        "choices": [{"index": 0, "message": msg, "finish_reason": finish}],
        "usage": usage,
    }


# ── Handler ─────────────────────────────────────────────────────────────────

class Handler(BaseHTTPRequestHandler):
    def _respond(self, code, body=None, content_type="application/json"):
        try:
            self.send_response(code)
            if body:
                b = body if isinstance(body, bytes) else body.encode()
                self.send_header("content-type", content_type)
                self.send_header("content-length", len(b))
                self.end_headers()
                self.wfile.write(b)
            else:
                self.end_headers()
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _forward(self, url, data):
        """Forward to upstream Anthropic endpoint, return (status, headers, body)."""
        req = urllib.request.Request(url, data=data, method="POST")
        req.add_header("User-Agent", "occ-proxy/1.0")
        req.add_header("x-api-key", KEY)
        req.add_header("content-type", "application/json; charset=utf-8")
        for k, v in self.headers.items():
            if k.lower() not in ("host", "content-length", "x-api-key",
                                 "authorization", "connection", "user-agent"):
                req.add_header(k, v)
        resp = urllib.request.urlopen(req, timeout=180, context=CTX)
        headers = [(k, v) for k, v in resp.getheaders()
                   if k.lower() not in ("transfer-encoding", "connection")]
        return resp.status, headers, resp.read()

    def do_HEAD(self):
        self._respond(200)

    def do_GET(self):
        if "/v1/models" in self.path:
            self._respond(200, MODELS_RESP)
        else:
            self._respond(404, b"{}")

    def do_POST(self):
        try:
            length = int(self.headers.get("content-length", 0))
            raw = self.rfile.read(length) if length else b""
            data = json.loads(raw)
        except Exception:
            self._respond(400)
            return

        model = data.get("model", "")

        if model in ANTHROPIC_MODELS:
            try:
                status, headers, body = self._forward(UPSTREAM + self.path, raw)
                self._respond(status, body)
            except urllib.error.HTTPError as e:
                self._respond(e.code, e.read())
            except Exception as e:
                self._respond(502, str(e))

        elif model in OPENAI_MODELS:
            try:
                oai_req = anthropic_to_openai(data)
                merged = call_openai(oai_req)
                anth_resp = openai_to_anthropic(merged, model)
                self._respond(200, json.dumps(anth_resp))
            except urllib.error.HTTPError as e:
                self._respond(e.code, e.read())
            except Exception as e:
                self._respond(502, str(e))

        else:
            self._respond(400,
                          json.dumps({"error": {"type": "invalid_request_error",
                                                "message": f"Unknown model: {model}"}}))

    def log_message(self, fmt, *args):
        return


def openai_to_anthropic(body: dict, model: str) -> dict:
    """OpenAI Chat Completion → Anthropic Message."""
    finish_map = {"stop": "end_turn", "length": "max_tokens",
                  "tool_calls": "tool_use", "content_filter": "end_turn"}

    choice = body.get("choices", [{}])[0]
    msg = choice.get("message", {})
    finish = choice.get("finish_reason", "stop")
    usage = body.get("usage", {})

    content_blocks = []

    reasoning = msg.get("reasoning_content", "")
    if reasoning:
        content_blocks.append({"type": "thinking", "thinking": reasoning,
                               "signature": ""})

    text = msg.get("content", "")
    if text:
        content_blocks.append({"type": "text", "text": text})

    tool_calls = msg.get("tool_calls", [])
    for i, tc in enumerate(tool_calls):
        fn = tc.get("function", {})
        args = fn.get("arguments", "{}")
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except json.JSONDecodeError:
                args = {}
        content_blocks.append({
            "type": "tool_use",
            "id": f"toolu_{uuid.uuid4().hex[:8]}",
            "name": fn.get("name", ""),
            "input": args,
        })

    if not content_blocks:
        content_blocks.append({"type": "text", "text": ""})

    return {
        "id": body.get("id", f"msg_{uuid.uuid4().hex[:24]}"),
        "type": "message",
        "role": "assistant",
        "content": content_blocks,
        "model": model,
        "stop_reason": finish_map.get(finish, finish),
        "stop_sequence": None,
        "usage": {
            "input_tokens": usage.get("prompt_tokens", 0),
            "output_tokens": usage.get("completion_tokens", 0),
        },
    }


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 8090), Handler).serve_forever()
