#!/usr/bin/env python3
"""Proxy that bridges Claude Code (Anthropic API) to OpenCode Go.
Claude Code validates models via GET /v1/models (Anthropic format) but
OpenCode Go returns OpenAI-format model lists. This proxy intercepts the
models endpoint and returns Anthropic-format, then forwards all POST
requests (actual messages) to the real OpenCode Go gateway transparently.
"""
import sys, os, json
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

ALL_MODELS = [
    "minimax-m3", "minimax-m2.7", "minimax-m2.5",
    "qwen3.7-max", "qwen3.7-plus", "qwen3.6-plus", "qwen3.5-plus",
]

MODELS_RESP = json.dumps({
    "data": [
        {"id": m, "type": "model", "created_at": "2025-01-01T00:00:00Z", "display_name": m}
        for m in ALL_MODELS
    ],
    "has_more": False,
    "first_id": ALL_MODELS[0],
    "last_id": ALL_MODELS[-1],
}).encode()


class Handler(BaseHTTPRequestHandler):
    def _respond(self, code, body=None):
        try:
            self.send_response(code)
            if body:
                self.send_header("content-type", "application/json")
                self.send_header("content-length", len(body))
            self.end_headers()
            if body:
                self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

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
            data = self.rfile.read(length) if length else b""
        except Exception:
            self._respond(400)
            return

        req = urllib.request.Request(UPSTREAM + self.path, data=data, method="POST")
        req.add_header("x-api-key", KEY)
        req.add_header("content-type", "application/json; charset=utf-8")
        for k, v in self.headers.items():
            if k.lower() not in ("host", "content-length", "x-api-key", "authorization", "connection"):
                req.add_header(k, v)

        try:
            resp = urllib.request.urlopen(req, timeout=120, context=CTX)
            body = resp.read()
            try:
                self.send_response(resp.status)
                for k, v in resp.getheaders():
                    if k.lower() not in ("transfer-encoding", "connection"):
                        self.send_header(k, v)
                self.end_headers()
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass
        except urllib.error.HTTPError as e:
            self._respond(e.code, e.read())
        except Exception as e:
            self._respond(502, str(e).encode())

    def log_message(self, fmt, *args):
        return


ThreadingHTTPServer(("127.0.0.1", 8090), Handler).serve_forever()
