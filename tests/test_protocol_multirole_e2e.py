"""End-to-end multi-role (Plan -> Work -> Verify -> Fix) and Cancel grace tests."""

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
    chunks = [
        {
            "id": "cmpl",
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
            "id": "cmpl",
            "object": "chat.completion.chunk",
            "choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}],
            "usage": {"prompt_tokens": 200, "completion_tokens": 50, "prompt_tokens_details": {"cached_tokens": 40}},
        },
    ]
    return ("".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n").encode("utf-8")


def _sse_text(text: str) -> bytes:
    chunks = [
        {
            "id": "cmpl",
            "object": "chat.completion.chunk",
            "choices": [{"index": 0, "delta": {"role": "assistant", "content": text}, "finish_reason": None}],
        },
        {
            "id": "cmpl",
            "object": "chat.completion.chunk",
            "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 250, "completion_tokens": 40, "prompt_tokens_details": {"cached_tokens": 80}},
        },
    ]
    return ("".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n").encode("utf-8")


def _start_multirole_mock_llm():
    port = _free_port()
    state = {"turn": 0, "phases_seen": [], "saw_cache_control": False}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            raw_sys = payload["messages"][0]["content"]
            if isinstance(raw_sys, list):
                if any(b.get("cache_control") == {"type": "ephemeral"} for b in raw_sys if isinstance(b, dict)):
                    state["saw_cache_control"] = True
                sys_prompt = " ".join(b.get("text", "") for b in raw_sys if isinstance(b, dict))
            else:
                sys_prompt = str(raw_sys)
            state["turn"] += 1
            t = state["turn"]
            if "Principal Engineering Planner" in sys_prompt:
                state["phases_seen"].append("plan")
                if t == 1:
                    data = _sse_tool_call(
                        "p1",
                        "ledger_update",
                        {"kind": "constraint", "key": "C1", "value": "Equilibrium within 1%", "hard": True, "status": "unchecked"},
                    )
                else:
                    data = _sse_text("Plan: compute shear in Python, write /app/calc.md, verify equilibrium.")
            elif "independent, skeptical Professional Engineer" in sys_prompt:
                state["phases_seen"].append("verify")
                if "verify_r1_done" not in state:
                    state["verify_r1_done"] = True
                    data = _sse_text("1. Missing equilibrium check summary in /app/calc.md.")
                else:
                    data = _sse_text("PASS")
            else:
                state["phases_seen"].append("work")
                if "fix_started" not in state and state.get("verify_r1_done"):
                    state["fix_started"] = True
                    data = _sse_tool_call("f1", "write_file", {"path": "/app/calc.md", "content": "Equilibrium OK: 200 == 200 kips\n"})
                elif "wrote_draft" not in state:
                    state["wrote_draft"] = True
                    data = _sse_tool_call("w1", "write_file", {"path": "/app/calc.md", "content": "Draft\n"})
                else:
                    data = _sse_text("Delivered /app/calc.md with verified equilibrium.")

            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, format, *args):
            return

    srv = HTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, port, state


@pytest.mark.asyncio
async def test_multirole_plan_work_verify_fix_loop() -> None:
    srv, llm_port, state = _start_multirole_mock_llm()
    ws_port = _free_port()
    env = {
        **os.environ,
        "PORT": str(ws_port),
        "MODEL_BASE_URL": f"http://127.0.0.1:{llm_port}/v1",
        "MODEL_API_KEY": "test-local-key",
        "MODEL_NAME": "claude-opus-5-5",
        "ENABLE_PLAN_VERIFY": "1",
        "MAX_FIX_ROUNDS": "2",
        "FINISH_MARGIN_SEC": "15",
    }
    proc = subprocess.Popen([sys.executable, str(ROOT / "serve.py")], cwd=str(ROOT), env=env)
    try:
        for _ in range(50):
            try:
                with socket.create_connection(("127.0.0.1", ws_port), timeout=0.2):
                    break
            except OSError:
                time.sleep(0.1)

        files: dict[str, bytes] = {}
        done_frame = None
        async with websockets.connect(f"ws://127.0.0.1:{ws_port}", max_size=16 * 2**20) as ws:
            await ws.send(
                json.dumps(
                    {
                        "type": "task",
                        "protocol": 1,
                        "session": "multirole-01",
                        "instruction": "Calculate seismic diaphragm shear and verify equilibrium per ASCE 7.",
                        "workdir": "/app",
                        "limits": {
                            "agent_timeout_sec": 3600,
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
                if kind in ("log", "usage"):
                    continue
                if kind == "write_file":
                    files[msg["path"]] = base64.b64decode(msg["content_b64"])
                    await ws.send(json.dumps({"type": "result", "id": msg["id"], "ok": True, "size": len(files[msg["path"]])}))
                elif kind == "done":
                    done_frame = msg
                    break

        assert done_frame is not None
        assert state["saw_cache_control"] is True
        assert "plan" in state["phases_seen"]
        assert "work" in state["phases_seen"]
        assert state["phases_seen"].count("verify") == 2
        assert b"Equilibrium OK" in files["/app/calc.md"]
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        srv.shutdown()
