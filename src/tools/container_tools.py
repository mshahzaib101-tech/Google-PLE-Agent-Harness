"""Task-container execution and file manipulation tools over protocol v1."""

from __future__ import annotations

import posixpath
from typing import Any, Optional

DEFAULT_CLIP_CHARS = 30_000


def clip_middle(text: str, limit: int = DEFAULT_CLIP_CHARS) -> str:
    """Truncates the middle of `text` if it exceeds `limit` characters."""
    if len(text) <= limit:
        return text
    head = limit * 2 // 3
    tail = limit - head
    return f"{text[:head]}\n[... {len(text) - limit} characters omitted ...]\n{text[-tail:]}"


def _make_tool(
    name: str,
    description: str,
    required: list[str],
    **properties: dict[str, Any],
) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": required,
            },
        },
    }


CORE_TOOLS: list[dict[str, Any]] = [
    _make_tool(
        "bash",
        (
            "Run a bash command inside the isolated task container (no internet access). "
            "Each call starts a fresh subshell in workdir; only filesystem changes persist."
        ),
        ["command"],
        command={"type": "string"},
        timeout_sec={"type": "integer", "description": "Timeout in seconds (default 120)."},
    ),
    _make_tool(
        "read_file",
        "Read a UTF-8 text file from the task container.",
        ["path"],
        path={"type": "string"},
    ),
    _make_tool(
        "write_file",
        "Create or overwrite a file in the task container; parent directories are created.",
        ["path", "content"],
        path={"type": "string"},
        content={"type": "string"},
        append={"type": "boolean", "description": "Append instead of overwrite for large files."},
    ),
    _make_tool(
        "edit_file",
        (
            "Replace exact text in a UTF-8 file. old_text must match uniquely unless "
            "replace_all is true."
        ),
        ["path", "old_text", "new_text"],
        path={"type": "string"},
        old_text={"type": "string"},
        new_text={"type": "string"},
        replace_all={"type": "boolean"},
    ),
]

READ_ONLY_CORE_TOOLS: list[dict[str, Any]] = CORE_TOOLS[:2]


class ContainerToolset:
    """Executes container file/shell tools safely within the task deadline."""

    def __init__(
        self,
        session: Any,
        finish_margin_sec: float = 180.0,
        clip_chars: int = DEFAULT_CLIP_CHARS,
    ) -> None:
        self.session = session
        self.finish_margin_sec = finish_margin_sec
        self.clip_chars = clip_chars

    def resolve_path(self, path: str) -> str:
        """Resolves a relative path against `session.workdir`."""
        return path if path.startswith("/") else posixpath.join(self.session.workdir, path)

    @staticmethod
    def _clamp_timeout(raw: Any, default: int, maximum: int) -> int:
        try:
            val = int(raw)
        except (TypeError, ValueError):
            return max(1, min(default, maximum))
        return max(1, min(val, maximum))

    async def bash(self, command: str, timeout_sec: Optional[int] = 120) -> str:
        cap = int((getattr(self.session, "limits", None) or {}).get("exec_timeout_sec") or 600)
        left = self.session.time_left()
        if left is not None:
            cap = min(cap, max(1, int(left - self.finish_margin_sec)))
        timeout = self._clamp_timeout(timeout_sec, 120, cap)
        result = await self.session.exec(command, timeout_sec=timeout)
        note = " (timed out)" if result.get("timed_out") else ""
        output = result.get("output") or "(no output)"
        return clip_middle(f"exit code {result['exit_code']}{note}\n{output}", self.clip_chars)

    async def read_file(self, path: str) -> str:
        data: bytes = await self.session.read_file(self.resolve_path(path))
        if b"\x00" in data[:8192]:
            return (
                f"{path} is a binary file ({len(data)} bytes); inspect it via bash "
                "(e.g. python3 with pypdf/openpyxl/python-docx/ifcopenshell or unzip -l)."
            )
        text = data.decode("utf-8", "replace") or "(empty file)"
        return clip_middle(text, self.clip_chars)

    async def write_file(self, path: str, content: str, append: bool = False) -> str:
        size = await self.session.write_file(
            self.resolve_path(path), content, append=bool(append)
        )
        return f"{path} now holds {size} bytes"

    async def edit_file(
        self, path: str, old_text: str, new_text: str, replace_all: bool = False
    ) -> str:
        resolved = self.resolve_path(path)
        text = (await self.session.read_file(resolved)).decode("utf-8")
        count = text.count(old_text) if old_text else 0
        if count == 0:
            return f"error: old_text not found in {path}"
        if count > 1 and not replace_all:
            return (
                f"error: old_text occurs {count} times in {path}; include more surrounding "
                "context or set replace_all=true."
            )
        updated = text.replace(old_text, new_text, -1 if replace_all else 1)
        await self.session.write_file(resolved, updated)
        return f"replaced {count if replace_all else 1} occurrence(s) in {path}"
