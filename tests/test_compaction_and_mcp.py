"""Tests for context compaction, ledger preservation, argument normalization, and MCP registry."""

from __future__ import annotations

import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.agent.compaction import (
    build_summary_request,
    splice_summary_notes,
    trim_old_tool_outputs,
)
from src.agent.orchestrator import parse_tool_arguments
from src.tools.ledger import EngineeringLedger
from src.tools.mcp_registry import MCPRegistry, unique_tool_name


def test_parse_tool_arguments_recovers_bad_json() -> None:
    call = {"arguments": "{invalid json"}
    res = parse_tool_arguments(call)
    assert isinstance(res, str) and res.startswith("error:")
    assert call["arguments"] == "{}"

    call2 = {"arguments": '{"x": NaN}'}
    res2 = parse_tool_arguments(call2)
    assert isinstance(res2, str) and res2.startswith("error:")
    assert call2["arguments"] == "{}"

    call3 = {"arguments": '{"path": "/app/a.txt"}'}
    assert parse_tool_arguments(call3) == {"path": "/app/a.txt"}


def test_compaction_trims_only_old_read_outputs_and_preserves_ledger() -> None:
    msgs = [
        {"role": "system", "content": "sys"},
        {"role": "user", "content": "task"},
    ]
    for i in range(16):
        msgs.append({"role": "assistant", "content": f"step {i}", "tool_calls": [{"id": f"t{i}"}]})
        msgs.append({"role": "tool", "tool_call_id": f"t{i}", "content": "X" * 1200})

    cut = trim_old_tool_outputs(msgs, force=False, keep_recent=4)
    assert cut >= 10
    # Unread/recent tool outputs remain intact
    assert len(msgs[-1]["content"]) == 1200

    ledger = EngineeringLedger()
    ledger.upsert_deliverable("/app/out.zip", "zip", status="draft")
    ledger.record_calculation("total_shear", "425.0 kips")

    req = build_summary_request(msgs)
    assert req is not None
    updated, removed = splice_summary_notes(msgs, "Completed geometry read.", ledger)
    assert removed > 0
    assert "425.0 kips" in updated[2]["content"]
    assert "/app/out.zip" in updated[2]["content"]
    # Kept tail must not begin with an orphaned tool message
    assert updated[3]["role"] != "tool"


class _FakeMCPClient:
    def __init__(self, session, url, client="praxis-ple"):
        self.url = url

    async def initialize(self):
        return None

    async def list_tools(self):
        return [
            {"name": "open_sheet", "description": "Open an Excel spreadsheet file", "inputSchema": {"type": "object"}},
            {"name": "read_mail", "description": "Search project emails", "inputSchema": {"type": "object"}},
        ]

    async def call_tool(self, name, arguments):
        return {"content": [{"type": "text", "text": f"called {name} with {arguments}"}]}


class _FakeSession:
    mcp_servers = [{"name": "apps", "url": "http://127.0.0.1:8000/mcp/"}]

    async def log(self, text):
        return None


@pytest.mark.asyncio
async def test_mcp_registry_direct_and_search() -> None:
    reg = MCPRegistry(_FakeSession(), _FakeMCPClient)
    tools, addon = await reg.connect_all(current_tool_count=6)
    assert len(tools) == 2
    assert "apps__open_sheet" in reg.tools_map
    assert "directly" in addon
    assert "apps__read_mail" in reg.find("emails")
    out = await reg.call("apps__open_sheet", {"file": "budget.xlsx"})
    assert "budget.xlsx" in out
    assert unique_tool_name("a" * 80, {"a" * 64}) != "a" * 64
