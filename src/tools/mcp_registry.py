"""Dynamic MCP tool discovery and execution bridge for PLE task containers."""

from __future__ import annotations

import json
import re
from typing import Any

DIRECT_MCP_CHARS = 40_000
MAX_TOTAL_TOOLS = 128
TOOL_RESULT_CHARS = 30_000


def unique_tool_name(name: str, taken: Any) -> str:
    """Truncates `name` to 64 chars and resolves collisions with `_2`, `_3`, ..."""
    sanitized = re.sub(r"[^A-Za-z0-9_-]", "_", name)[:64]
    candidate = sanitized
    n = 1
    while candidate in taken:
        n += 1
        candidate = f"{sanitized[: 63 - len(str(n))]}_{n}"
    return candidate


MCP_PROXY_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "mcp_find",
            "description": (
                "Search the task's local MCP application tools by keyword or name and return "
                "their descriptions and JSON parameter schemas."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Tool name or descriptive keywords."}
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "mcp_call",
            "description": "Invoke one of the task's local MCP tools by exact listed name.",
            "parameters": {
                "type": "object",
                "properties": {
                    "tool": {"type": "string", "description": "Exact tool name from catalog."},
                    "arguments": {"type": "object", "description": "JSON arguments object."},
                },
                "required": ["tool", "arguments"],
            },
        },
    },
]


class MCPRegistry:
    """Connects to task MCP servers and exposes tools directly or via search proxy."""

    def __init__(self, session: Any, client_cls: Any, client_name: str = "praxis-ple") -> None:
        self.session = session
        self._client_cls = client_cls
        self._client_name = client_name
        self.tools_map: dict[str, tuple[Any, dict[str, Any]]] = {}
        self.server_names: dict[str, list[str]] = {}

    async def connect_all(self, current_tool_count: int) -> tuple[list[dict[str, Any]], str]:
        """Connects to all MCP servers in `session.mcp_servers`.

        Returns `(extra_tool_schemas, system_prompt_addon)`.
        """
        for spec in getattr(self.session, "mcp_servers", None) or []:
            srv_name = spec.get("name", "mcp")
            srv_url = spec.get("url", "")
            client = self._client_cls(self.session, srv_url, client=self._client_name)
            try:
                await client.initialize()
                discovered = await client.list_tools()
            except Exception as exc:  # noqa: BLE001 — unavailable MCP server must not crash task
                await self.session.log(f"MCP server {srv_name} unavailable: {exc}")
                continue
            for t in discovered:
                raw_name = f"{srv_name}__{t.get('name', 'tool')}"
                key = unique_tool_name(raw_name, self.tools_map)
                self.tools_map[key] = (client, t)
                self.server_names.setdefault(srv_name, []).append(key)
            await self.session.log(f"MCP server {srv_name}: {len(discovered)} tool(s)")

        if not self.tools_map:
            return [], ""

        functions = [
            {
                "type": "function",
                "function": {
                    "name": key,
                    "description": (t.get("description") or t.get("name") or key)[:1024],
                    "parameters": (
                        {
                            k: v
                            for k, v in (t.get("inputSchema") or {}).items()
                            if k != "$schema"
                        }
                        or {"type": "object", "properties": {}}
                    ),
                },
            }
            for key, (_, t) in self.tools_map.items()
        ]
        if (
            len(json.dumps(functions)) <= DIRECT_MCP_CHARS
            and current_tool_count + len(functions) <= MAX_TOTAL_TOOLS
        ):
            return functions, (
                "\n\nThe task also provides local application tools exposed directly as "
                "`<server>__<tool>` functions."
            )

        catalog_lines = [
            f"- {srv}: {', '.join(names)}" for srv, names in self.server_names.items()
        ]
        addon = (
            "\n\nThe task provides local MCP application tools listed below by server. "
            "Use `mcp_find` to inspect parameter schemas and `mcp_call` to invoke them:\n"
            + "\n".join(catalog_lines)
        )
        return list(MCP_PROXY_TOOLS), addon

    def find(self, query: str, limit: int = 8) -> str:
        """Ranks registered MCP tools against `query` and returns matching schemas."""
        tokens = [w for w in re.split(r"[^a-z0-9]+", query.lower()) if w]

        def _score(item: tuple[str, tuple[Any, dict[str, Any]]]) -> int:
            name, (_, t) = item
            nl = name.lower()
            desc = (t.get("description") or "").lower()
            return (
                (100 if query == name else 0)
                + sum(4 for w in tokens if w in nl)
                + sum(1 for w in tokens if w in desc)
            )

        ranked = [
            item for item in sorted(self.tools_map.items(), key=_score, reverse=True)[:limit]
            if _score(item) > 0
        ]
        if not ranked:
            return (
                f"No MCP tool matched {query!r}. Check the listed names in the system prompt "
                "or try broader keywords."
            )
        blocks = [
            f"{name}: {(t.get('description') or '')[:400]}\nparameters: "
            f"{json.dumps(t.get('inputSchema') or {})}"
            for name, (_, t) in ranked
        ]
        while len(blocks) > 1 and len("\n\n".join(blocks)) > TOOL_RESULT_CHARS:
            blocks.pop()
        return "\n\n".join(blocks)

    async def call(self, tool_key: str, arguments: dict[str, Any]) -> str:
        """Calls a registered MCP tool and formats its response as plain text."""
        if tool_key not in self.tools_map:
            return f"error: unknown MCP tool {tool_key!r}; use mcp_find first"
        client, meta = self.tools_map[tool_key]
        result = await client.call_tool(meta["name"], arguments)
        parts: list[str] = []
        content = result.get("content") if isinstance(result.get("content"), list) else []
        for item in content:
            if not isinstance(item, dict):
                continue
            kind = item.get("type")
            if kind == "text":
                parts.append(str(item.get("text", "")))
            elif kind in ("resource", "resource_link"):
                payload = item.get("resource") if kind == "resource" else item
                parts.append(json.dumps(payload)[:TOOL_RESULT_CHARS])
            else:
                parts.append(f"[{kind or 'unknown'} content omitted]")
        if not parts and result.get("structuredContent") is not None:
            parts.append(json.dumps(result["structuredContent"]))
        text = "\n".join(parts) or "(no content)"
        return f"error: {text}" if result.get("isError") else text
