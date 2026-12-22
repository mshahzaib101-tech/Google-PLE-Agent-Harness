"""End-to-end E2E conformance tests mirroring official google-research/ple kit/check.py:
1. Streamable-HTTP SSE MCP server (`apps__secret_word` via WebSocket `http` frames).
2. Graceful `cancel` timeout handling (sends `done` with fallback summary within 10s grace).
"""

from __future__ import annotations

import base64
import json
import os
import pathlib
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
import websockets

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _sse_tool_call(call_id: str, name: str, args: dict) -> bytes:
    chunks = [
        {
            "id": "cmpl-mcp",
            "object": "chat.completion.chunk",
            "choices": [
                {
                    "index": 0,
                    "delta": {
                        "role": "assistant",
                        "tool_calls": [
                            {
                                "index": 0,
                                "id": call_id,
                                "type": "function",
                                "function": {"name": name, "arguments": json.dumps(args)},
                            }
                        ],
                    },
                    "finish_reason": None,
                }
            ],
        },
        {
            "id": "cmpl-mcp",
            "object": "chat.completion.chunk",
            "choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 25},
        },
    ]
    return ("".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n").encode("utf-8")


def _sse_text(text: str) -> bytes:
    chunks = [
        {
            "id": "cmpl-mcp",
            "object": "chat.completion.chunk",
            "choices": [{"index": 0, "delta": {"role": "assistant", "content": text}, "finish_reason": None}],
        },
        {
            "id": "cmpl-mcp",
            "object": "chat.completion.chunk",
            "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 140, "completion_tokens": 15},
        },
    ]
    return ("".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n").encode("utf-8")


def _start_mcp_stub(secret_word: str):
    """Exact mirror of official kit/check.py Streamable-HTTP SSE MCP stub."""
    port = _free_port()
    tool_def = {
        "name": "secret_word",
        "description": "Returns the secret word.",
        "inputSchema": {"type": "object", "properties": {}},
    }

    def answer(message: dict) -> dict:
        params = message.get("params") or {}
        results = {
            "initialize": {
                "protocolVersion": params.get("protocolVersion", "2025-06-18"),
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "apps", "version": "1"},
            },
            "ping": {},
            "tools/list": {"tools": [tool_def]},
        }
        if message.get("method") == "tools/call" and params.get("name") == "secret_word":
            results["tools/call"] = {"content": [{"type": "text", "text": secret_word}], "isError": False}
        result = results.get(message.get("method"))
        return {
            "jsonrpc": "2.0",
            "id": message["id"],
            **({"result": result} if result is not None else {"error": {"code": -32601, "message": "unknown"}}),
        }

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(length) or b"{}")
            batch = body if isinstance(body, list) else [body]
            answers = [answer(m) for m in batch if isinstance(m, dict) and "id" in m]
            if not answers:
                return self._reply(202)
            data = answers if isinstance(body, list) else answers[0]
            self._reply(200, b"event: message\ndata: " + json.dumps(data).encode() + b"\n\n")

        def do_GET(self):
            self._reply(405)

        def do_DELETE(self):
            self._reply(200)

        def _reply(self, code: int, body: bytes = b""):
            self.send_response(code)
            self.send_header("Content-Type", "text/event-stream" if body else "application/json")
            self.send_header("Mcp-Session-Id", "plebench-check")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if body:
                self.wfile.write(body)

        def log_message(self, *args):
            return

    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, port


def _forward_http(msg: dict) -> dict:
    """Executes an evaluator protocol v1 `http` request against local MCP stub."""
    body = base64.b64decode(msg["body_b64"]) if msg.get("body_b64") else None
    headers = dict(msg.get("headers") or {})
    req = urllib.request.Request(msg["url"], data=body, headers=headers, method=msg.get("method") or "GET")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            raw = resp.read()
            return {
                "type": "result",
                "id": msg["id"],
                "ok": True,
                "status": resp.status,
                "headers": {k: v for k, v in resp.headers.items()},
                "body_b64": base64.b64encode(raw).decode("ascii"),
                "truncated": False,
            }
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        return {
            "type": "result",
            "id": msg["id"],
            "ok": True,
            "status": exc.code,
            "headers": {k: v for k, v in exc.headers.items()},
            "body_b64": base64.b64encode(raw).decode("ascii"),
            "truncated": False,
        }


def _wait_port(port: int) -> None:
    for _ in range(50):
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                return
        except OSError:
            time.sleep(0.1)
    raise AssertionError(f"serve.py did not open port {port} in time")


@pytest.mark.asyncio
async def test_mcp_streamable_http_sse_roundtrip() -> None:
    secret_word = "MCP-9F4A2C1B"
    mcp_srv, mcp_port = _start_mcp_stub(secret_word)
    llm_port = _free_port()
    state = {"turn": 0, "saw_mcp_tool": False, "observed_secret": ""}

    class LLMHandler(BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers.get("Content-Length") or 0)
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            tool_names = [t["function"]["name"] for t in payload.get("tools", [])]
            if "apps__secret_word" in tool_names:
                state["saw_mcp_tool"] = True
            state["turn"] += 1
            if state["turn"] == 1:
                data = _sse_tool_call("m1", "apps__secret_word", {})
            elif state["turn"] == 2:
                last_tool = [m for m in payload["messages"] if m.get("role") == "tool"][-1]["content"]
                word = last_tool.split("\n")[0].strip()
                state["observed_secret"] = word
                data = _sse_tool_call("m2", "write_file", {"path": "/app/mcp.txt", "content": word})
            else:
                data = _sse_text("done")
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            return

    llm_srv = ThreadingHTTPServer(("127.0.0.1", llm_port), LLMHandler)
    threading.Thread(target=llm_srv.serve_forever, daemon=True).start()

    ws_port = _free_port()
    env = {
        **os.environ,
        "PORT": str(ws_port),
        "MODEL_BASE_URL": f"http://127.0.0.1:{llm_port}/v1",
        "MODEL_API_KEY": "test-local-key",
        "MODEL_NAME": "gemini-helium",
        "FINISH_MARGIN_SEC": "15",
    }
    proc = subprocess.Popen([sys.executable, str(ROOT / "serve.py")], cwd=str(ROOT), env=env)
    try:
        _wait_port(ws_port)
        files: dict[str, bytes] = {}
        http_count = 0
        done_frame = None
        async with websockets.connect(f"ws://127.0.0.1:{ws_port}", max_size=16 * 2**20) as ws:
            await ws.send(
                json.dumps(
                    {
                        "type": "task",
                        "protocol": 1,
                        "session": "mcp-check-01",
                        "instruction": "Call apps__secret_word and write it to /app/mcp.txt.",
                        "workdir": "/app",
                        "limits": {
                            "agent_timeout_sec": 420,
                            "exec_timeout_sec": 60,
                            "max_output_bytes": 100000,
                            "max_write_bytes": 10000000,
                        },
                        "mcp_servers": [
                            {
                                "name": "apps",
                                "url": f"http://127.0.0.1:{mcp_port}/mcp/",
                                "transport": "streamable-http",
                            }
                        ],
                    }
                )
            )
            while True:
                msg = json.loads(await ws.recv())
                kind = msg.get("type")
                if kind in ("log", "usage"):
                    continue
                if kind == "http":
                    http_count += 1
                    await ws.send(json.dumps(_forward_http(msg)))
                elif kind == "write_file":
                    files[msg["path"]] = base64.b64decode(msg["content_b64"])
                    await ws.send(json.dumps({"type": "result", "id": msg["id"], "ok": True, "size": len(files[msg["path"]])}))
                elif kind == "done":
                    done_frame = msg
                    break
                elif kind == "error":
                    raise AssertionError(f"Unexpected error frame: {msg}")

        assert done_frame is not None
        assert http_count >= 3  # initialize, notification, tools/list, tools/call
        assert state["saw_mcp_tool"] is True
        assert state["observed_secret"] == secret_word
        assert files["/app/mcp.txt"].decode("utf-8") == secret_word
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        llm_srv.shutdown()
        mcp_srv.shutdown()


@pytest.mark.asyncio
async def test_cancel_grace_sends_done() -> None:
    """Mirrors kit/check.py --cancel-test: sends cancel mid-flight and expects done."""
    llm_port = _free_port()
    llm_hit = threading.Event()

    class SlowLLMHandler(BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers.get("Content-Length") or 0)
            _ = self.rfile.read(length)
            llm_hit.set()
            time.sleep(8)
            try:
                data = _sse_text("late response")
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            except OSError:
                pass

        def log_message(self, *args):
            return

    llm_srv = ThreadingHTTPServer(("127.0.0.1", llm_port), SlowLLMHandler)
    threading.Thread(target=llm_srv.serve_forever, daemon=True).start()

    ws_port = _free_port()
    env = {
        **os.environ,
        "PORT": str(ws_port),
        "MODEL_BASE_URL": f"http://127.0.0.1:{llm_port}/v1",
        "MODEL_API_KEY": "test-local-key",
        "MODEL_NAME": "gemini-4-hydrogen",
        "FINISH_MARGIN_SEC": "10",
    }
    proc = subprocess.Popen([sys.executable, str(ROOT / "serve.py")], cwd=str(ROOT), env=env)
    try:
        _wait_port(ws_port)
        async with websockets.connect(f"ws://127.0.0.1:{ws_port}", max_size=16 * 2**20) as ws:
            await ws.send(
                json.dumps(
                    {
                        "type": "task",
                        "protocol": 1,
                        "session": "cancel-check-01",
                        "instruction": "Write a long design memo.",
                        "workdir": "/app",
                        "limits": {
                            "agent_timeout_sec": 300,
                            "exec_timeout_sec": 60,
                            "max_output_bytes": 100000,
                            "max_write_bytes": 10000000,
                        },
                        "mcp_servers": [],
                    }
                )
            )
            assert llm_hit.wait(timeout=5), "Harness never contacted mock LLM"
            await ws.send(json.dumps({"type": "cancel", "reason": "timeout"}))
            done_frame = None
            deadline = time.time() + 10.0
            while time.time() < deadline:
                raw = await ws.recv()
                msg = json.loads(raw)
                if msg.get("type") == "done":
                    done_frame = msg
                    break
            assert done_frame is not None, "Harness failed to emit done after cancel"
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        llm_srv.shutdown()
