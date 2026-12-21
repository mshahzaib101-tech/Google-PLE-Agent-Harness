"""Two-stage context compaction preserving Claude thinking signatures and task ledger."""

from __future__ import annotations

import json
from typing import Any, Callable, Optional

from ..tools.ledger import EngineeringLedger
from .prompts import COMPACTION_SUMMARY_PROMPT

KEEP_RECENT_TOOL_RESULTS = 12
UNREAD_KEEP_CHARS = 600
TRIMMED_KEEP_CHARS = 400


def estimate_tokens(messages: list[dict[str, Any]]) -> int:
    """Rough token estimate (~4 JSON chars/token), skipping opaque Responses API blobs."""
    total_chars = 0
    for m in messages:
        filtered = {k: v for k, v in m.items() if k != "output_items"}
        total_chars += len(json.dumps(filtered, ensure_ascii=False))
    return total_chars // 4


def _unread_tool_ids(messages: list[dict[str, Any]]) -> set[int]:
    last_assistant = max(
        (i for i, m in enumerate(messages) if m.get("role") == "assistant"),
        default=0,
    )
    return {id(m) for m in messages[last_assistant:] if m.get("role") == "tool"}


def trim_old_tool_outputs(
    messages: list[dict[str, Any]],
    force: bool = False,
    target_tokens: Optional[int] = None,
    keep_recent: int = KEEP_RECENT_TOOL_RESULTS,
) -> int:
    """Stage 1 compaction: truncates older already-read tool outputs in place."""
    unread = _unread_tool_ids(messages)
    tool_entries = [(i, m) for i, m in enumerate(messages) if m.get("role") == "tool"]
    candidates = tool_entries if force else tool_entries[:-keep_recent]
    est = estimate_tokens(messages)
    cut_count = 0
    for _, msg in candidates:
        if force and target_tokens is not None and est <= target_tokens:
            break
        content = msg.get("content") or ""
        if len(content) > 600 and id(msg) not in unread:
            est -= (len(content) - TRIMMED_KEEP_CHARS) // 4
            msg["content"] = (
                content[:TRIMMED_KEEP_CHARS]
                + "\n[... trimmed to preserve context; re-run tool if needed ...]"
            )
            cut_count += 1
    return cut_count


def cut_unread_outputs(
    messages: list[dict[str, Any]],
    clip_fn: Callable[[str, int], str],
    context_window: Optional[int] = None,
    compact_threshold: Optional[int] = None,
) -> int:
    """Last-resort truncation for unread tool outputs after a context-full error."""
    unread = _unread_tool_ids(messages)
    targets = [
        m for m in messages
        if id(m) in unread and len(m.get("content") or "") > 2 * UNREAD_KEEP_CHARS
    ]
    if not targets:
        return 0
    share: Optional[int] = None
    if context_window and compact_threshold:
        rest = estimate_tokens(messages) - sum(len(m["content"]) for m in targets) // 4
        share = max(UNREAD_KEEP_CHARS, (compact_threshold - rest) * 4 // len(targets))
    for m in targets:
        size = len(m["content"])
        keep = size // 2 if share is None or share >= size - 100 else share
        m["content"] = clip_fn(m["content"], max(UNREAD_KEEP_CHARS, keep))
    return len(targets)


def splice_summary_notes(
    messages: list[dict[str, Any]],
    notes_text: str,
    ledger: EngineeringLedger,
    keep_tail: int = 6,
) -> tuple[list[dict[str, Any]], int]:
    """Replaces older turns with summary notes + live Engineering State Ledger."""
    cut = len(messages) - keep_tail
    while cut > 3 and messages[cut].get("role") == "tool":
        cut -= 1
    if cut < 10:
        return messages, 0
    combined = (
        "## Compacted Work Notes (earlier turns summarized)\n"
        f"{notes_text.strip()}\n\n"
        f"{ledger.render_markdown()}"
    )
    updated = messages[:2] + [{"role": "user", "content": combined}] + messages[cut:]
    return updated, cut - 2


def build_summary_request(messages: list[dict[str, Any]], keep_tail: int = 6) -> Optional[list[dict[str, Any]]]:
    """Builds the message slice sent to summarize earlier turns, or None if too short."""
    cut = len(messages) - keep_tail
    while cut > 3 and messages[cut].get("role") == "tool":
        cut -= 1
    if cut < 10:
        return None
    return messages[:cut] + [{"role": "user", "content": COMPACTION_SUMMARY_PROMPT}]
