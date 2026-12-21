"""Praxis-PLE multi-role autonomous engineering agent orchestrator.

Implements:
- Adaptive Plan -> Work -> Independent Verify -> Fix workflow with deadline budgets
- Fast direct-worker mode for short smoke/MCP checks (< 600s)
- Dynamic MCP discovery (direct schemas or ranked search proxy)
- In-memory Engineering State Ledger surviving context compaction
- Hard-gate verification aligned with PLE's `s = 0.4*p + 0.6*G*O'` scoring model
- Full live token/USD cost accounting across all 11 Google-sponsored models
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Any, Optional

from ..models.client import (
    CutOff,
    OutOfTime,
    ResilientModelClient,
    StreamCut,
    strip_inline_think,
)
from ..tools.container_tools import (
    CORE_TOOLS,
    DEFAULT_CLIP_CHARS,
    READ_ONLY_CORE_TOOLS,
    ContainerToolset,
    clip_middle,
)
from ..tools.domains import build_domain_guidance, detect_domains
from ..tools.ledger import LEDGER_TOOLS, EngineeringLedger
from ..tools.mcp_registry import MCPRegistry
from ..verification.gate_evaluator import evaluate_ledger_gates
from .compaction import (
    build_summary_request,
    cut_unread_outputs,
    estimate_tokens,
    splice_summary_notes,
    trim_old_tool_outputs,
)
from .prompts import PLANNER_SYSTEM, VERIFIER_SYSTEM, WORKER_SYSTEM


def _env_bool(name: str, default: bool) -> bool:
    val = os.environ.get(name)
    if val is None:
        return default
    return val.strip().lower() in ("1", "true", "yes", "on")


@dataclass
class HarnessConfig:
    """Runtime configuration parsed strictly from non-secret environment variables."""

    enable_plan_verify: bool = True
    enable_domain_guidance: bool = True
    max_fix_rounds: int = 2
    plan_time_share: float = 0.08
    verify_time_share: float = 0.20
    finish_margin_sec: float = 180.0
    tool_result_chars: int = DEFAULT_CLIP_CHARS
    min_step_sec: float = 120.0
    min_task_sec_for_plan_verify: float = 600.0
    max_nudges: int = 2

    @classmethod
    def from_env(cls) -> "HarnessConfig":
        return cls(
            enable_plan_verify=_env_bool("ENABLE_PLAN_VERIFY", True),
            enable_domain_guidance=_env_bool("ENABLE_DOMAIN_GUIDANCE", True),
            max_fix_rounds=max(0, int(os.environ.get("MAX_FIX_ROUNDS", "2"))),
            plan_time_share=max(0.02, min(0.25, float(os.environ.get("PLAN_TIME_SHARE", "0.08")))),
            verify_time_share=max(0.05, min(0.35, float(os.environ.get("VERIFY_TIME_SHARE", "0.20")))),
            finish_margin_sec=max(10.0, float(os.environ.get("FINISH_MARGIN_SEC", "180"))),
            tool_result_chars=max(4000, int(os.environ.get("TOOL_RESULT_CHARS", "30000"))),
        )


def parse_tool_arguments(call: dict[str, Any]) -> dict[str, Any] | str:
    """Parses tool arguments as JSON object and normalizes invalid JSON to `{}`."""

    def _reject(const: str) -> None:
        raise ValueError(f"{const} is not valid JSON")

    try:
        parsed = json.loads(call.get("arguments") or "{}", parse_constant=_reject)
        if not isinstance(parsed, dict):
            raise ValueError("arguments must be a JSON object")
        call["arguments"] = (
            json.dumps(parsed, ensure_ascii=False).encode("utf-8", "replace").decode("utf-8")
        )
        return parsed
    except ValueError as exc:
        call["arguments"] = "{}"
        return f"error: invalid JSON tool arguments ({exc}); retry with a valid JSON object"


class PraxisHarness:
    """Main autonomous engineering agent harness bound to a single PLE task session."""

    def __init__(
        self,
        session: Any,
        mcp_client_cls: Any,
        config: Optional[HarnessConfig] = None,
        model_client: Optional[ResilientModelClient] = None,
    ) -> None:
        self.session = session
        self.config = config or HarnessConfig.from_env()
        self.ledger = EngineeringLedger()
        self.mcp = MCPRegistry(session, mcp_client_cls)
        self.container = ContainerToolset(
            session,
            finish_margin_sec=self.config.finish_margin_sec,
            clip_chars=self.config.tool_result_chars,
        )
        self.worker_tools: list[dict[str, Any]] = list(CORE_TOOLS) + list(LEDGER_TOOLS)
        self.readonly_tools: list[dict[str, Any]] = list(READ_ONLY_CORE_TOOLS) + list(LEDGER_TOOLS)
        self.mcp_addon = ""
        self.domain_addon = ""
        self.finish_margin = self.config.finish_margin_sec
        self._active_messages: list[dict[str, Any]] = []

        self.llm = model_client or ResilientModelClient(
            log_fn=session.log,
            usage_fn=session.usage,
            time_left_fn=session.time_left,
            on_context_overflow=self._handle_context_overflow,
        )

    async def _handle_context_overflow(self, _prompt_tokens: int, context_window: Optional[int]) -> bool:
        if not self._active_messages:
            return False
        trimmed = trim_old_tool_outputs(
            self._active_messages,
            force=True,
            target_tokens=self.llm.compact_threshold(),
        )
        if trimmed > 0:
            await self.session.log(f"context overflow: trimmed {trimmed} old tool result(s)")
            self.llm.prompt_tokens = estimate_tokens(self._active_messages)
            return True
        compacted = await self._summarize_messages(self._active_messages)
        if compacted:
            return True
        cut = cut_unread_outputs(
            self._active_messages,
            clip_middle,
            context_window=context_window,
            compact_threshold=self.llm.compact_threshold(),
        )
        if cut > 0:
            await self.session.log(f"context overflow: shortened {cut} unread tool output(s)")
            self.llm.prompt_tokens = estimate_tokens(self._active_messages)
            return True
        return False

    async def _summarize_messages(self, messages: list[dict[str, Any]]) -> bool:
        req = build_summary_request(messages)
        if req is None:
            return False
        try:
            notes = await self.llm.complete(
                messages=req,
                tools=[],
                phase="compact",
                tool_choice="none",
                reserve_sec=self.finish_margin,
            )
        except Exception as exc:  # noqa: BLE001
            await self.session.log(f"context summary failed: {str(exc)[:160]}")
            return False
        text = strip_inline_think(notes.text)
        if not text:
            return False
        updated, removed = splice_summary_notes(messages, text, self.ledger)
        if removed <= 0:
            return False
        messages[:] = updated
        self.llm.prompt_tokens = estimate_tokens(messages)
        await self.session.log(f"context: compacted {removed} messages with ledger preservation")
        return True

    async def _setup(self) -> None:
        left = self.session.time_left()
        self.finish_margin = (
            self.config.finish_margin_sec
            if left is None
            else min(self.config.finish_margin_sec, max(left, 0.0) / 4.0)
        )
        self.container.finish_margin_sec = self.finish_margin

        # Generic discipline detection (Fair-Play compliant: prompt vocabulary only)
        if self.config.enable_domain_guidance:
            domains = detect_domains(self.session.instruction)
            self.ledger.domains = domains
            self.domain_addon = build_domain_guidance(domains)
            if domains:
                await self.session.log(f"detected domain(s): {', '.join(domains)}")

        # Discover task-container MCP application servers
        mcp_tools, mcp_addon = await self.mcp.connect_all(len(self.worker_tools))
        if mcp_tools:
            self.worker_tools.extend(mcp_tools)
            self.mcp_addon = mcp_addon

    async def _dispatch_tool(self, name: str, args: dict[str, Any]) -> str:
        await self.session.log(f"tool:{name} {json.dumps(args)[:320]}")
        try:
            if name == "ledger_update":
                return self._handle_ledger_update(args)
            if name == "ledger_read":
                return self.ledger.render_markdown()
            if name == "mcp_find":
                return self.mcp.find(str(args.get("query", "")))
            if name == "mcp_call":
                target = str(args.get("tool", ""))
                inner_args = args.get("arguments") or {}
                if isinstance(inner_args, str):
                    inner_args = json.loads(inner_args)
                return clip_middle(await self.mcp.call(target, inner_args), self.config.tool_result_chars)
            if name in self.mcp.tools_map:
                return clip_middle(await self.mcp.call(name, args), self.config.tool_result_chars)
            if name == "bash":
                return await self.container.bash(args["command"], args.get("timeout_sec", 120))
            if name == "read_file":
                return await self.container.read_file(args["path"])
            if name == "write_file":
                return await self.container.write_file(
                    args["path"], args["content"], bool(args.get("append", False))
                )
            if name == "edit_file":
                return await self.container.edit_file(
                    args["path"],
                    args["old_text"],
                    args["new_text"],
                    bool(args.get("replace_all", False)),
                )
            return f"error: unknown tool {name!r}"
        except Exception as exc:  # noqa: BLE001 — return errors to model instead of crashing task
            return f"error: {type(exc).__name__}: {exc}"

    def _handle_ledger_update(self, args: dict[str, Any]) -> str:
        kind = str(args.get("kind", "")).lower()
        key = str(args.get("key", "")).strip()
        value = str(args.get("value", "")).strip()
        if kind == "deliverable":
            return self.ledger.upsert_deliverable(
                path=key,
                fmt=str(args.get("fmt", "")),
                status=str(args.get("status", "pending")),
                notes=value,
            )
        if kind == "constraint":
            return self.ledger.upsert_constraint(
                constraint_id=key,
                description=value,
                hard=bool(args.get("hard", True)),
                status=str(args.get("status", "unchecked")),
                evidence=str(args.get("evidence", "")),
            )
        if kind == "calculation":
            return self.ledger.record_calculation(key, value)
        if kind == "assumption":
            return self.ledger.add_assumption(value or key)
        return f"error: unknown ledger kind {kind!r}"

    async def _run_role_loop(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        phase: str,
        reserve_sec: float,
        is_final: bool = False,
    ) -> str:
        """Executes a tool-calling loop until completion or phase reserve deadline."""
        self._active_messages = messages
        nudges = 0
        head = ""

        while True:
            left = self.session.time_left()
            if left is not None and left < reserve_sec:
                return await self._wrap_up(messages, phase, "Time budget reached for this step.")

            try:
                reply = await self.llm.complete(
                    messages=messages,
                    tools=tools,
                    phase=phase,
                    tool_choice="auto",
                    reserve_sec=reserve_sec,
                    on_partial_text=(
                        (lambda txt: setattr(self.session, "final_message", txt))
                        if is_final
                        else None
                    ),
                )
            except (OutOfTime, CutOff):
                return await self._wrap_up(
                    messages, phase, "Time budget reached while contacting the model."
                )

            parsed_args = [parse_tool_arguments(c) for c in reply.calls.values()]
            if reply.text or reply.calls:
                messages.append(reply.to_message())
            visible_text = strip_inline_think(head + reply.text)
            if is_final and visible_text:
                self.session.final_message = visible_text

            if not reply.calls:
                if strip_inline_think(reply.text) and reply.finish == "length":
                    nudges = 0
                    head += reply.text
                    messages.append(
                        {
                            "role": "user",
                            "content": (
                                "Your response hit the output token limit. Continue right where you "
                                "stopped, and write long content directly to files using `write_file`."
                            ),
                        }
                    )
                    continue
                if strip_inline_think(reply.text) or nudges >= self.config.max_nudges:
                    return visible_text or (self.session.final_message if is_final else "")
                nudges += 1
                messages.append(
                    {
                        "role": "user",
                        "content": (
                            "Continue the task. When finished, reply without tool calls with your "
                            "complete summary."
                        ),
                    }
                )
                continue

            nudges = 0
            head = ""
            for call, args in zip(reply.calls.values(), parsed_args):
                result = (
                    await self._dispatch_tool(call["name"], args)
                    if isinstance(args, dict)
                    else args
                )
                if reply.finish == "length" and isinstance(args, str):
                    result += " (reply hit output token limit; write large files in parts)"
                messages.append(
                    {"role": "tool", "tool_call_id": call["id"], "content": result}
                )

            left_now = self.session.time_left()
            if left_now is not None:
                budget_left = max(0, int((left_now - reserve_sec) // 60))
                messages[-1]["content"] += f"\n[{budget_left} min left in step | {int(left_now // 60)} min total]"

            if self.llm.prompt_tokens > self.llm.compact_threshold():
                trimmed = trim_old_tool_outputs(messages, force=False)
                if trimmed:
                    await self.session.log(f"[{phase}] trimmed {trimmed} old tool result(s)")
                    self.llm.prompt_tokens = estimate_tokens(messages)
                if self.llm.prompt_tokens > self.llm.compact_threshold():
                    await self._summarize_messages(messages)

    async def _wrap_up(self, messages: list[dict[str, Any]], phase: str, reason: str) -> str:
        messages.append(
            {
                "role": "user",
                "content": (
                    f"{reason} Stop calling tools and immediately summarize what you completed, "
                    "exact deliverable paths, verified results, and any open items."
                ),
            }
        )
        left = self.session.time_left()
        reserve = 0.0 if left is None else max(0.0, left - max(5.0, min(60.0, left * 0.5)))
        try:
            reply = await self.llm.complete(
                messages=messages,
                tools=[],
                phase=phase,
                tool_choice="none",
                reserve_sec=reserve,
            )
            text = strip_inline_think(reply.text)
            return text or self.session.final_message
        except Exception:  # noqa: BLE001
            return self.session.final_message

    def _has_time_for(self, reserve_sec: float) -> bool:
        left = self.session.time_left()
        return left is None or (left - reserve_sec) >= self.config.min_step_sec

    async def run(self) -> str:
        """Executes the full autonomous engineering workflow for one PLE task."""
        await self._setup()
        total = self.session.time_left()
        use_plan_verify = self.config.enable_plan_verify and (
            total is None or total >= self.config.min_task_sec_for_plan_verify
        )

        def _reserve(share: float) -> float:
            return self.finish_margin if total is None else max(self.finish_margin, total * share)

        task = self.session.instruction
        plan_text = ""

        # Phase 1: Reconnaissance & Structured Plan (long-horizon tasks)
        if use_plan_verify:
            plan_reserve = _reserve(1.0 - self.config.plan_time_share)
            plan_mins = int((total * self.config.plan_time_share) // 60) if total else 30
            plan_msgs = [
                {
                    "role": "system",
                    "content": PLANNER_SYSTEM.format(
                        workdir=self.session.workdir,
                        domain_addon=self.domain_addon,
                        mcp_addon=self.mcp_addon,
                        plan_minutes=max(1, plan_mins),
                    ),
                },
                {"role": "user", "content": task},
            ]
            plan_text = await self._run_role_loop(
                plan_msgs, self.readonly_tools, phase="plan", reserve_sec=plan_reserve
            )
            await self.session.log(f"plan completed ({len(plan_text)} chars)")

        # Phase 2: Compute-First Execution
        work_reserve = _reserve(self.config.verify_time_share) if use_plan_verify else self.finish_margin
        total_mins = int(total // 60) if total else "unlimited"
        worker_prompt = task
        if plan_text:
            worker_prompt = (
                f"{task}\n\n## Engineering Plan\n{plan_text}\n\n"
                f"{self.ledger.render_markdown()}"
            )
        work_msgs = [
            {
                "role": "system",
                "content": WORKER_SYSTEM.format(
                    workdir=self.session.workdir,
                    domain_addon=self.domain_addon,
                    mcp_addon=self.mcp_addon,
                    minutes=total_mins,
                ),
            },
            {"role": "user", "content": worker_prompt},
        ]
        summary = await self._run_role_loop(
            work_msgs, self.worker_tools, phase="work", reserve_sec=work_reserve, is_final=True
        )

        # Phase 3: Independent Hard-Gate Verification & Fix Loop
        if use_plan_verify:
            for rnd in range(1, self.config.max_fix_rounds + 1):
                verify_reserve = _reserve(self.config.verify_time_share / 2.0)
                if not self._has_time_for(verify_reserve):
                    break
                gate_report = evaluate_ledger_gates(self.ledger)
                review_prompt = (
                    f"## Task\n{task}\n\n"
                    f"## Plan\n{plan_text}\n\n"
                    f"{self.ledger.render_markdown()}\n\n"
                    f"## Automated Ledger Gate Check\n{gate_report.to_prompt_feedback()}\n\n"
                    f"## Worker Summary\n{summary}"
                )
                verifier_msgs = [
                    {
                        "role": "system",
                        "content": VERIFIER_SYSTEM.format(workdir=self.session.workdir),
                    },
                    {"role": "user", "content": review_prompt},
                ]
                verdict = await self._run_role_loop(
                    verifier_msgs,
                    self.readonly_tools,
                    phase=f"verify_r{rnd}",
                    reserve_sec=verify_reserve,
                )
                await self.session.log(f"verifier round {rnd}: {verdict[:400]}")
                cleaned = verdict.strip("*_. \r\n\t").upper()
                if cleaned in ("", "PASS") or not self._has_time_for(self.finish_margin):
                    break
                work_msgs.append(
                    {
                        "role": "user",
                        "content": (
                            f"Independent verification round {rnd} identified these gaps:\n"
                            f"{verdict}\n\n"
                            "Fix every gap, re-verify the files on disk, update the ledger, "
                            "and reply with your updated final summary."
                        ),
                    }
                )
                summary = (
                    await self._run_role_loop(
                        work_msgs,
                        self.worker_tools,
                        phase=f"fix_r{rnd}",
                        reserve_sec=self.finish_margin,
                        is_final=True,
                    )
                    or summary
                )

        await self.session.log(f"usage summary: {json.dumps(self.llm.usage_tracker.summary())}")
        return summary or self.session.final_message
