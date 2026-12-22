"""Multi-provider streaming LLM client for PLE-compatible endpoints.

Supports all 12 Google-sponsored models via `MODEL_BASE_URL` / `MODEL_API_KEY`
and handles provider-specific wire quirks documented in google-research/ple
`docs/models.md` without exposing secrets.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import types
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

import openai

from .registry import ModelSpec, estimate_cost_usd, get_model_spec, recommended_effort

RETRY_WAITS = (5, 15, 30, 60, 120)
MIN_OUTPUT = 1024
CONTEXT_MARGIN = 1024

CONTEXT_FULL_RE = re.compile(
    r"context.?(length|window|size|limit)|maximum context|too many tokens"
    r"|prompt is too long|maximum prompt length"
    r"|(input|prompt|request|messages?)\b[^.]{0,40}(too long|exceed)"
    r"|exceed[^.]{0,40}(token|context)",
    re.I,
)
WINDOW_RE = re.compile(
    r"maximum context length (?:is |of )?(\d+)"
    r"|context (?:window|length|size)(?: limit)?(?: is| of)? (\d+)"
    r"|tokens? > (\d+) maximum|maximum number of tokens allowed \((\d+)\)"
    r"|maximum prompt length is (\d+)",
    re.I,
)
PROMPT_RE = re.compile(
    r"(\d+) input tokens|(\d+) in the messages|prompt is too long: (\d+)"
    r"|input token count \((\d+)\)|request contains (\d+) tokens",
    re.I,
)
UNSUPPORTED_RE = re.compile(
    r"unsupported|unrecogni[sz]ed|unknown|not supported|does not support"
    r"|not (allowed|permitted)|extra (inputs|fields)|unexpected",
    re.I,
)
RESPONSES_ONLY_RE = re.compile(
    r"/v1/responses|not supported.{0,80} in /v1/chat/completions"
)

CALL_FIELDS = {"index", "id", "type", "function"}
FUNCTION_FIELDS = {"name", "arguments"}
DELTA_FIELDS = {
    "role",
    "content",
    "tool_calls",
    "function_call",
    "refusal",
    "audio",
    "annotations",
    "reasoning_content",
    "reasoning",
}
BAD_REQUEST_CODES = frozenset(
    {"invalid_request_error", "context_length_exceeded", "invalid_value", "invalid_prompt"}
)


class OutOfTime(Exception):
    """Raised when retrying a failed model call would exceed the deadline."""


class CutOff(asyncio.TimeoutError):
    """Raised when a streamed reply hits its per-call reserve deadline."""


class StreamBadRequest(openai.OpenAIError):
    """Raised when an SSE stream emits a non-retryable bad-request error."""


class StreamCut(openai.OpenAIError):
    """Raised when an SSE stream terminates before reporting a finish reason."""


def strip_inline_think(text: str) -> str:
    """Removes inline `<think>...</think>` reasoning blocks from visible output."""
    return re.sub(r"<think>.*?(</think>|$)", "", text or "", flags=re.S).strip()


def _extra_fields(part: Any, known: set[str]) -> dict[str, Any]:
    fields = getattr(part, "model_extra", None) or {}
    return {k: v for k, v in fields.items() if k not in known and v is not None}


def _merge_thinking_blocks(blocks: list[dict[str, Any]], incoming: list[Any]) -> list[dict[str, Any]]:
    out = [dict(b) for b in blocks]
    for b in incoming:
        if not isinstance(b, dict):
            continue
        last = out[-1] if out else None
        if (
            last is None
            or last.get("signature")
            or last.get("data")
            or b.get("data")
            or last.get("type") != b.get("type")
        ):
            out.append(dict(b))
            continue
        last["thinking"] = (last.get("thinking") or "") + (b.get("thinking") or "")
        if b.get("signature"):
            last["signature"] = b["signature"]
    return out


def _merge_extra(old: Any, new: Any, key: str = "") -> Any:
    if key == "thinking_blocks" and isinstance(new, list):
        return _merge_thinking_blocks(old if isinstance(old, list) else [], new)
    if isinstance(old, dict) and isinstance(new, dict):
        return {**old, **{k: _merge_extra(old.get(k), v, k) for k, v in new.items()}}
    if isinstance(old, list) and isinstance(new, list):
        return old + new
    return new


def _is_signed_block(block: Any) -> bool:
    return isinstance(block, dict) and bool(block.get("signature") or block.get("data"))


def _drop_unsigned_thinking(message: dict[str, Any]) -> dict[str, Any]:
    if isinstance(message.get("thinking_blocks"), list):
        message["thinking_blocks"] = [b for b in message["thinking_blocks"] if _is_signed_block(b)]
    pf = message.get("provider_specific_fields")
    if isinstance(pf, dict) and isinstance(pf.get("thinking_blocks"), list):
        message["provider_specific_fields"] = {
            **pf,
            "thinking_blocks": [b for b in pf["thinking_blocks"] if _is_signed_block(b)],
        }
    return message


def mark_prompt_cache(messages: list[dict[str, Any]], enabled: bool) -> list[dict[str, Any]]:
    """Marks system prompt and newest message with ephemeral cache breakpoints for Claude."""
    if not enabled or not messages:
        return messages
    out = list(messages)
    for idx in {0, len(out) - 1}:
        m = out[idx]
        content = m.get("content")
        if isinstance(content, str) and content:
            out[idx] = {
                **m,
                "content": [
                    {
                        "type": "text",
                        "text": content,
                        "cache_control": {"type": "ephemeral"},
                    }
                ],
            }
        else:
            out[idx] = {**m, "cache_control": {"type": "ephemeral"}}
    return out


def to_responses_input(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Converts Chat Completions conversation history to Responses API input items."""
    items: list[dict[str, Any]] = []
    for m in messages:
        role = m["role"]
        if role == "tool":
            items.append(
                {
                    "type": "function_call_output",
                    "call_id": m["tool_call_id"],
                    "output": m["content"],
                }
            )
        elif role != "assistant":
            items.append({"role": role, "content": m["content"]})
        elif "output_items" in m:
            calls = iter(m.get("tool_calls") or [])
            for item in m["output_items"]:
                if item.get("type") == "function_call":
                    call = next(calls, None)
                    if call:
                        item = {
                            **item,
                            "call_id": call["id"],
                            "name": call["function"]["name"],
                            "arguments": call["function"]["arguments"],
                        }
                items.append(item)
        else:
            if m.get("content"):
                items.append({"role": "assistant", "content": m["content"]})
            for c in m.get("tool_calls") or []:
                items.append(
                    {
                        "type": "function_call",
                        "call_id": c["id"],
                        "name": c["function"]["name"],
                        "arguments": c["function"]["arguments"],
                    }
                )
    return items


def classify_stream_error(error: Any) -> openai.OpenAIError:
    """Classifies an in-stream error object as bad-request or transient cut."""

    def _field(name: str) -> Any:
        return error.get(name) if isinstance(error, dict) else getattr(error, name, None)

    msg = str(_field("message") or "")
    named = {_field("type"), _field("code")} & BAD_REQUEST_CODES
    if named or CONTEXT_FULL_RE.search(msg):
        return StreamBadRequest(msg)
    return StreamCut(f"stream error: {msg}")


@dataclass
class AccumulatedReply:
    """Accumulated result of a single streamed completion call."""

    text: str = ""
    reasoning: str = ""
    calls: dict[int, dict[str, Any]] = field(default_factory=dict)
    usage: Any = None
    finish: Optional[str] = None
    extra: dict[str, Any] = field(default_factory=dict)
    _by_index: dict[int, int] = field(default_factory=dict)
    _by_id: dict[str, int] = field(default_factory=dict)
    _last: Optional[int] = None

    @staticmethod
    def _is_new_call(call: dict[str, Any], name: str) -> bool:
        if not call["name"]:
            return False
        if name != call["name"]:
            return True
        try:
            return isinstance(json.loads(call["arguments"]), dict)
        except ValueError:
            return False

    def add_call_delta(self, part: Any) -> None:
        """Appends a streamed tool-call delta while preserving provider metadata."""
        index = getattr(part, "index", None)
        call_id = getattr(part, "id", None) or ""
        fn = getattr(part, "function", None)
        name = (getattr(fn, "name", None) or "") if fn else ""
        key = self._by_index.get(index) if index is not None else None
        if key is not None and call_id and self.calls[key]["id"] not in ("", call_id):
            key = None
        if key is not None and not call_id and name and self._is_new_call(self.calls[key], name):
            key = None
        if key is None and call_id:
            key = self._by_id.get(call_id)
        if (
            key is None
            and index is None
            and not call_id
            and self._last is not None
            and not (name and self._is_new_call(self.calls[self._last], name))
        ):
            key = self._last
        if key is None:
            key = len(self.calls)
            self.calls[key] = {
                "id": "",
                "name": "",
                "arguments": "",
                "extra": {},
                "function_extra": {},
            }
        if index is not None:
            self._by_index[index] = key
        if call_id:
            self._by_id[call_id] = key
        call = self.calls[key]
        call["id"] = call["id"] or call_id
        call["name"] = call["name"] or name
        call["arguments"] += (getattr(fn, "arguments", None) or "") if fn else ""
        call["extra"] = _merge_extra(call["extra"], _extra_fields(part, CALL_FIELDS))
        if fn:
            call["function_extra"] = _merge_extra(
                call["function_extra"], _extra_fields(fn, FUNCTION_FIELDS)
            )
        self._last = key

    def to_message(self) -> dict[str, Any]:
        """Builds an assistant message dict safe to echo back to strict providers."""
        msg: dict[str, Any] = {**self.extra, "role": "assistant", "content": self.text or None}
        if self.calls:
            msg["tool_calls"] = [
                {
                    **c["extra"],
                    "id": c["id"],
                    "type": "function",
                    "function": {
                        **c["function_extra"],
                        "name": c["name"],
                        "arguments": c["arguments"],
                    },
                }
                for c in self.calls.values()
            ]
        if self.reasoning:
            msg["reasoning_content"] = self.reasoning
        return _drop_unsigned_thinking(msg)


@dataclass
class UsageTracker:
    """Tracks token usage and fixed competition USD cost per phase and total."""

    model_name: str
    input_tokens: int = 0
    output_tokens: int = 0
    cached_read_tokens: int = 0
    calls: int = 0
    total_cost_usd: float = 0.0
    by_phase: dict[str, dict[str, float]] = field(default_factory=dict)

    def record(
        self,
        phase: str,
        prompt_tokens: int,
        completion_tokens: int,
        cached_tokens: int = 0,
    ) -> float:
        cost = estimate_cost_usd(
            self.model_name,
            prompt_tokens,
            completion_tokens,
            cached_tokens,
            prompt_context_tokens=prompt_tokens,
        )
        self.input_tokens += prompt_tokens
        self.output_tokens += completion_tokens
        self.cached_read_tokens += cached_tokens
        self.calls += 1
        self.total_cost_usd = round(self.total_cost_usd + cost, 8)
        bucket = self.by_phase.setdefault(
            phase,
            {"calls": 0, "input_tokens": 0, "output_tokens": 0, "cached_tokens": 0, "cost_usd": 0.0},
        )
        bucket["calls"] += 1
        bucket["input_tokens"] += prompt_tokens
        bucket["output_tokens"] += completion_tokens
        bucket["cached_tokens"] += cached_tokens
        bucket["cost_usd"] = round(bucket["cost_usd"] + cost, 8)
        return cost

    def summary(self) -> dict[str, Any]:
        return {
            "model": self.model_name,
            "calls": self.calls,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "cached_read_tokens": self.cached_read_tokens,
            "estimated_cost_usd": round(self.total_cost_usd, 6),
            "by_phase": self.by_phase,
        }


class ResilientModelClient:
    """Adaptive, deadline-aware streaming model client for PLE harnesses."""

    def __init__(
        self,
        model_name: Optional[str] = None,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        max_output_tokens: Optional[int] = None,
        compact_at_tokens: Optional[int] = None,
        reasoning_effort: Optional[str] = None,
        log_fn: Optional[Callable[[str], Any]] = None,
        usage_fn: Optional[Callable[[str, int, int, int], Any]] = None,
        time_left_fn: Optional[Callable[[], Optional[float]]] = None,
        on_context_overflow: Optional[Callable[[int, Optional[int]], Any]] = None,
    ) -> None:
        self.model_name = model_name or os.environ.get("MODEL_NAME", "")
        self.spec: ModelSpec = get_model_spec(self.model_name)
        self.client = openai.AsyncOpenAI(
            base_url=base_url if base_url is not None else os.environ.get("MODEL_BASE_URL"),
            api_key=(api_key if api_key is not None else os.environ.get("MODEL_API_KEY")) or "none",
            max_retries=0,
            timeout=900,
        )
        self.output_ceiling = max_output_tokens or int(
            os.environ.get("MAX_OUTPUT_TOKENS") or self.spec.default_max_output
        )
        self.base_compact_at = compact_at_tokens or int(
            os.environ.get("COMPACT_AT_TOKENS") or self.spec.default_compact_tokens
        )
        self.context_window: Optional[int] = self.spec.context_window
        self.prompt_tokens: int = 0
        self.max_output: int = self.output_ceiling
        self.token_limit_param: str = "max_completion_tokens"
        effort = recommended_effort(
            self.model_name, reasoning_effort or os.environ.get("REASONING_EFFORT")
        )
        self.effort: dict[str, str] = {"reasoning_effort": effort} if effort else {}
        self.responses_mode: bool = self.spec.use_responses_api
        self.cache_mark: bool = self.spec.requires_explicit_cache_marks
        self.usage_tracker = UsageTracker(model_name=self.model_name)
        self._log_fn = log_fn
        self._usage_fn = usage_fn
        self._time_left_fn = time_left_fn or (lambda: None)
        self._on_context_overflow = on_context_overflow

    async def _log(self, msg: str) -> None:
        if self._log_fn is not None:
            res = self._log_fn(msg)
            if asyncio.iscoroutine(res):
                await res

    def remaining_output_room(self) -> Optional[int]:
        if not self.context_window or not self.prompt_tokens:
            return None
        return self.context_window - self.prompt_tokens - CONTEXT_MARGIN

    def output_limit(self) -> int:
        room = self.remaining_output_room()
        if room is None:
            return self.output_ceiling
        return max(MIN_OUTPUT, min(self.output_ceiling, room))

    def compact_threshold(self) -> int:
        if not self.context_window:
            return self.base_compact_at
        reserve = min(self.output_ceiling, self.context_window // 2)
        return max(
            self.context_window // 4,
            min(self.base_compact_at, self.context_window - reserve - CONTEXT_MARGIN),
        )

    def _learn_context(self, error: str) -> bool:
        w = WINDOW_RE.search(error)
        p = PROMPT_RE.search(error)
        if w:
            self.context_window = int(next(g for g in w.groups() if g))
        if p:
            self.prompt_tokens = int(next(g for g in p.groups() if g))
        return bool(p and self.context_window)

    def _adapt_on_bad_request(self, error: str) -> bool:
        if not self.responses_mode and RESPONSES_ONLY_RE.search(error):
            self.responses_mode = True
            return True
        if (
            self.token_limit_param == "max_completion_tokens"
            and "max_completion_tokens" in error
            and UNSUPPORTED_RE.search(error)
        ):
            self.token_limit_param = "max_tokens"
            return True
        if self.effort and re.search(r"reasoning[._]effort", error):
            self.effort = {}
            return True
        if not UNSUPPORTED_RE.search(error):
            excl = re.search(r"(\d+)\s*\(exclusive\)", error)
            stated = re.search(
                r"at most (\d+)|(\d+), which is the maximum|"
                r"maximum (?:allowed )?(?:number of )?(?:output|completion) tokens (?:is |of )?(\d+)",
                error,
                re.I,
            )
            new_cap: Optional[int] = None
            if excl:
                new_cap = int(excl.group(1)) - 1
            elif stated:
                new_cap = int(next(g for g in stated.groups() if g))
            elif re.search(r"max_?(completion_)?tokens|maxOutputTokens|output tokens", error, re.I):
                new_cap = self.max_output // 2
            if new_cap is not None and MIN_OUTPUT <= new_cap < self.max_output:
                self.output_ceiling = new_cap
                return True
        return False

    async def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        phase: str = "work",
        tool_choice: str = "auto",
        reserve_sec: float = 180.0,
        effort_override: Optional[str] = None,
        on_partial_text: Optional[Callable[[str], None]] = None,
    ) -> AccumulatedReply:
        """Streams a completion with automatic retries, quirk adaptation, and usage logging."""
        waits = iter(RETRY_WAITS)
        while True:
            try:
                reply = await self._stream_once(
                    messages=messages,
                    tools=tools,
                    tool_choice=tool_choice,
                    reserve_sec=reserve_sec,
                    effort_override=effort_override,
                    on_partial_text=on_partial_text,
                )
                if reply.finish is None:
                    raise StreamCut("stream ended without finish_reason")
                await self._record_usage(phase, reply)
                return reply
            except openai.APIStatusError as exc:
                err_str = str(exc)
                if exc.status_code == 400:
                    if CONTEXT_FULL_RE.search(err_str):
                        measured = self._learn_context(err_str)
                        if measured and self.remaining_output_room() and self.output_limit() < self.max_output:
                            continue
                        if self._on_context_overflow is not None:
                            res = self._on_context_overflow(self.prompt_tokens, self.context_window)
                            compacted = await res if asyncio.iscoroutine(res) else res
                            if compacted:
                                continue
                    if self._adapt_on_bad_request(err_str):
                        await self._log(f"[{phase}] adapted request parameters after HTTP 400")
                        continue
                if not (exc.status_code in (408, 409, 429) or exc.status_code >= 500):
                    raise
                failure: Exception = exc
            except StreamBadRequest as exc:
                err_str = str(exc)
                if CONTEXT_FULL_RE.search(err_str) and self._on_context_overflow is not None:
                    self._learn_context(err_str)
                    res = self._on_context_overflow(self.prompt_tokens, self.context_window)
                    compacted = await res if asyncio.iscoroutine(res) else res
                    if compacted:
                        continue
                if self._adapt_on_bad_request(err_str):
                    continue
                raise
            except (openai.APIError, StreamCut) as exc:
                failure = exc

            wait = next(waits, None)
            if wait is None:
                raise failure
            left = self._time_left_fn()
            if left is not None and left - wait < reserve_sec:
                await self._log(f"[{phase}] model failed ({str(failure)[:200]}); no time to retry")
                raise OutOfTime(str(failure)[:200]) from failure
            await self._log(f"[{phase}] model call failed ({str(failure)[:180]}); retrying in {wait}s")
            await asyncio.sleep(wait)

    async def _stream_once(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        tool_choice: str,
        reserve_sec: float,
        effort_override: Optional[str],
        on_partial_text: Optional[Callable[[str], None]],
    ) -> AccumulatedReply:
        left = self._time_left_fn()
        self.max_output = self.output_limit()
        reply = AccumulatedReply()
        effort_kwargs = self.effort
        if effort_override and self.spec.supports_reasoning_effort:
            safe_eff = recommended_effort(self.model_name, effort_override)
            effort_kwargs = {"reasoning_effort": safe_eff} if safe_eff else {}

        # Guard: Claude Opus 5.5 rejects forced tool choice; only allow 'auto' or 'none'
        safe_choice = tool_choice if tool_choice in ("auto", "none") else "auto"

        async def _consume() -> None:
            if self.responses_mode:
                await self._consume_responses(reply, messages, tools, safe_choice, effort_kwargs)
                return
            kwargs: dict[str, Any] = {
                "model": self.model_name,
                "messages": mark_prompt_cache(messages, self.cache_mark),
                "stream": True,
                "stream_options": {"include_usage": True},
                self.token_limit_param: self.max_output,
            }
            if tools:
                kwargs["tools"] = tools
                kwargs["tool_choice"] = safe_choice
            if effort_kwargs:
                kwargs.update(effort_kwargs)
            stream = await self.client.chat.completions.create(**kwargs)
            async for chunk in stream:
                reply.usage = chunk.usage or reply.usage
                if not chunk.choices:
                    continue
                choice = chunk.choices[0]
                delta = choice.delta
                reply.finish = choice.finish_reason or reply.finish
                if delta.content:
                    reply.text += delta.content
                rc = getattr(delta, "reasoning_content", None) or getattr(delta, "reasoning", None)
                if rc:
                    reply.reasoning += rc
                reply.extra = _merge_extra(reply.extra, _extra_fields(delta, DELTA_FIELDS))
                for part in delta.tool_calls or []:
                    reply.add_call_delta(part)

        timeout = None if left is None else max(1.0, left - reserve_sec)
        try:
            await asyncio.wait_for(_consume(), timeout=timeout)
        except asyncio.TimeoutError as exc:
            if on_partial_text and reply.text:
                on_partial_text(strip_inline_think(reply.text))
            raise CutOff() from exc
        except asyncio.CancelledError:
            if on_partial_text and reply.text:
                on_partial_text(strip_inline_think(reply.text))
            raise
        except openai.APIError as exc:
            said = {
                "message": getattr(exc, "message", None) or str(exc),
                "type": getattr(exc, "type", None),
                "code": getattr(exc, "code", None),
            }
            if isinstance(exc, openai.APIStatusError) or isinstance(classify_stream_error(said), StreamCut):
                raise
            raise StreamBadRequest(said["message"]) from exc

        for idx, call in reply.calls.items():
            call["id"] = call["id"] or f"call_{idx}_{len(messages)}"
            call["name"] = call["name"].split("<|")[0].strip()
        return reply

    async def _consume_responses(
        self,
        reply: AccumulatedReply,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        tool_choice: str,
        effort_kwargs: dict[str, str],
    ) -> None:
        effort = effort_kwargs.get("reasoning_effort")
        kwargs: dict[str, Any] = {
            "model": self.model_name,
            "input": to_responses_input(messages),
            "tools": [{"type": "function", **t["function"], "strict": False} for t in tools],
            "tool_choice": tool_choice,
            "stream": True,
            "store": False,
            "include": ["reasoning.encrypted_content"],
            "max_output_tokens": self.max_output,
        }
        if effort:
            kwargs["reasoning"] = {"effort": effort}
        stream = await self.client.responses.create(**kwargs)
        async for event in stream:
            kind = getattr(event, "type", "")
            if kind == "response.output_text.delta":
                reply.text += event.delta or ""
            elif kind in ("error", "response.failed"):
                raise classify_stream_error(
                    getattr(getattr(event, "response", None), "error", None) or event
                )
            elif kind in ("response.completed", "response.incomplete"):
                done = event.response
                items = [i.model_dump(exclude_none=True) for i in done.output or []]
                reply.extra = {"output_items": items}
                reply.text = "".join(
                    part.get("text", "")
                    for item in items
                    if item.get("type") == "message"
                    for part in item.get("content") or []
                    if part.get("type") == "output_text"
                )
                for item in items:
                    if item.get("type") == "function_call":
                        reply.calls[len(reply.calls)] = {
                            "id": item.get("call_id") or "",
                            "name": item.get("name") or "",
                            "arguments": item.get("arguments") or "",
                            "extra": {},
                            "function_extra": {},
                        }
                u = done.usage
                if u is not None:
                    d = getattr(u, "input_tokens_details", None)
                    reply.usage = types.SimpleNamespace(
                        prompt_tokens=u.input_tokens or 0,
                        completion_tokens=u.output_tokens or 0,
                        prompt_tokens_details=types.SimpleNamespace(
                            cached_tokens=getattr(d, "cached_tokens", 0) or 0
                        ),
                    )
                reason = getattr(done.incomplete_details, "reason", None)
                if kind == "response.completed":
                    reply.finish = "tool_calls" if reply.calls else "stop"
                else:
                    reply.finish = reason if reason == "content_filter" else "length"

    async def _record_usage(self, phase: str, reply: AccumulatedReply) -> None:
        if reply.usage is None:
            return
        pt = int(reply.usage.prompt_tokens or 0)
        ct = int(reply.usage.completion_tokens or 0)
        details = getattr(reply.usage, "prompt_tokens_details", None)
        cached = int(getattr(details, "cached_tokens", 0) or 0)
        self.prompt_tokens = pt
        self.usage_tracker.record(phase, pt, ct, cached)
        if self._usage_fn is not None:
            res = self._usage_fn(self.model_name, pt, ct, cached)
            if asyncio.iscoroutine(res):
                await res
