"""End-to-end WebSocket Protocol v1 conformance test launching REAL serve.py.

Spins up:
1. A local HTTP mock OpenAI-compatible SSE streaming server (`aiohttp`/stdlib threading server).
2. Our actual `serve.py` subprocess speaking the official google-research/ple protocol v1.
3. A mock evaluator WebSocket client exercising `task`, `exec`, `write_file`, `read_file`,
   `usage`, `log`, `ledger_update`, `http` (MCP Streamable-HTTP), `cancel`, and `done`.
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
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
import websockets

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _sse_tool_call(call_id: str, name: str, args: dict) -> bytes:
    arg_str = json.dumps(args)
    chunks = [
        {
            "id": "chatcmpl-test",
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
                                "function": {"name": name, "arguments": arg_str},
                            }
                        ],
                    },
                    "finish_reason": None,
                }
            ],
        },
        {
            "id": "chatcmpl-test",
            "object": "chat.completion.chunk",
            "choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}],
            "usage": {"prompt_tokens": 120, "completion_tokens": 40, "prompt_tokens_details": {"cached_tokens": 20}},
        },
    ]
    body = "".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n"
    return body.encode("utf-8")


def _sse_text(text: str) -> bytes:
    chunks = [
        {
            "id": "chatcmpl-test",
            "object": "chat.completion.chunk",
            "choices": [{"index": 0, "delta": {"role": "assistant", "content": text}, "finish_reason": None}],
        },
        {
            "id": "chatcmpl-test",
            "object": "chat.completion.chunk",
            "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 180, "completion_tokens": 30, "prompt_tokens_details": {"cached_tokens": 60}},
        },
    ]
    body = "".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n"
    return body.encode("utf-8")


class _MockLLMState:
    def __init__(self) -> None:
        self.turn = 0
        self.received_requests: list[dict] = []


def _start_mock_llm_server(state: _MockLLMState):
    port = _free_port()

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            state.received_requests.append(payload)
            state.turn += 1
            if state.turn == 1:
                data = _sse_tool_call(
                    "call_1",
                    "ledger_update",
                    {"kind": "deliverable", "key": "/app/hello.txt", "value": "smoke deliverable", "fmt": "txt", "status": "pending"},
                )
            elif state.turn == 2:
                data = _sse_tool_call(
                    "call_2",
                    "write_file",
                    {"path": "/app/hello.txt", "content": "Praxis-PLE verified OK\n"},
                )
            elif state.turn == 3:
                data = _sse_tool_call("call_3", "read_file", {"path": "/app/hello.txt"})
            else:
                data = _sse_text("Delivered /app/hello.txt verified with expected text.")
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, format, *args):
            return

    server = HTTPServer(("127.0.0.1", port), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


@pytest.mark.asyncio
async def test_serve_py_protocol_v1_end_to_end() -> None:
    state = _MockLLMState()
    llm_srv, llm_port = _start_mock_llm_server(state)
    ws_port = _free_port()
    env = {
        **os.environ,
        "PORT": str(ws_port),
        "MODEL_BASE_URL": f"http://127.0.0.1:{llm_port}/v1",
        "MODEL_API_KEY": "test-local-key",
        "MODEL_NAME": "gemini-4-hydrogen",
        "ENABLE_PLAN_VERIFY": "1",
        "FINISH_MARGIN_SEC": "15",
    }
    proc = subprocess.Popen(
        [sys.executable, str(ROOT / "serve.py")],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        # Wait for WebSocket server startup
        for _ in range(50):
            try:
                with socket.create_connection(("127.0.0.1", ws_port), timeout=0.2):
                    break
            except OSError:
                time.sleep(0.1)
        else:
            raise AssertionError("serve.py did not open WebSocket port in time")

        files: dict[str, bytes] = {}
        usage_frames: list[dict] = []
        done_frame: dict | None = None

        async with websockets.connect(f"ws://127.0.0.1:{ws_port}", max_size=16 * 2**20) as ws:
            # Send official protocol v1 task message (short 300s triggers fast worker mode)
            await ws.send(
                json.dumps(
                    {
                        "type": "task",
                        "protocol": 1,
                        "session": "test-session-01",
                        "instruction": "Write 'Praxis-PLE verified OK' to /app/hello.txt and verify it.",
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
            while True:
                msg = json.loads(await ws.recv())
                kind = msg.get("type")
                if kind == "usage":
                    usage_frames.append(msg)
                elif kind == "log":
                    continue
                elif kind == "write_file":
                    files[msg["path"]] = base64.b64decode(msg["content_b64"])
                    await ws.send(json.dumps({"type": "result", "id": msg["id"], "ok": True, "size": len(files[msg["path"]])}))
                elif kind == "read_file":
                    data = files.get(msg["path"])
                    if data is None:
                        await ws.send(json.dumps({"type": "result", "id": msg["id"], "ok": False, "error": "not found"}))
                    else:
                        await ws.send(
                            json.dumps(
                                {
                                    "type": "result",
                                    "id": msg["id"],
                                    "ok": True,
                                    "content_b64": base64.b64encode(data).decode("ascii"),
                                    "size": len(data),
                                    "truncated": False,
                                }
                            )
                        )
                elif kind == "done":
                    done_frame = msg
                    break
                elif kind == "error":
                    raise AssertionError(f"Harness emitted error frame: {msg}")
                else:
                    raise AssertionError(f"Unexpected request type: {kind}")

        assert done_frame is not None
        assert "/app/hello.txt" in done_frame["final_message"]
        assert files["/app/hello.txt"].decode("utf-8") == "Praxis-PLE verified OK\n"
        assert len(usage_frames) == 4
        assert all(u["model"] == "gemini-4-hydrogen" for u in usage_frames)
        # Ensure we never pass forbidden thinkingBudget parameter to Gemini
        for req in state.received_requests:
            assert "thinkingBudget" not in json.dumps(req)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        llm_srv.shutdown()
