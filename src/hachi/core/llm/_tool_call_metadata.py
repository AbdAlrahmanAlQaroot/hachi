"""Helpers for preserving provider-specific tool-call metadata (BB-241)."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from hachi.core.llm._client import BaseLLMClient, Message, ToolCall


def extract_extra_content(raw: Mapping[str, Any]) -> dict[str, Any]:
    """Return provider-specific ``extra_content`` metadata from a raw wire object."""
    value = raw.get("extra_content")
    return dict(value) if isinstance(value, dict) and value else {}


def build_openai_tool_call(block: Mapping[str, Any]) -> dict[str, Any]:
    """Convert an internal ``tool_use`` history block into an OpenAI wire tool call."""
    tool_call: dict[str, Any] = {
        "id": block["id"],
        "type": "function",
        "function": {
            "name": block["name"],
            "arguments": json.dumps(block.get("input", {})),
        },
    }
    extra = extract_extra_content(block)
    if extra:
        tool_call["extra_content"] = extra
    return tool_call


def strip_extra_content(
    content: str | list[dict[str, Any]],
) -> str | list[dict[str, Any]]:
    """Copy message content without the ``extra_content`` that Anthropic rejects."""
    if isinstance(content, str):
        return content
    return [{k: v for k, v in block.items() if k != "extra_content"} for block in content]


def same_endpoint(first: BaseLLMClient, second: BaseLLMClient) -> bool:
    """Return whether two clients send their requests to the same provider API."""
    first_url: object = getattr(first, "base_url", None)
    return first_url == getattr(second, "base_url", None)


def make_history_portable(messages: Sequence[Message]) -> None:
    """Rewrite the tool calls in *messages* so that any provider accepts them.

    Drops ``extra_content`` and renumbers the call ids, because providers reject
    unknown fields and each other's id formats. The messages keep their identity and
    get new content blocks.

    Args:
        messages: The history to rewrite, oldest first.
    """
    ids: dict[str, str] = {}
    count = 0
    for message in messages:
        if isinstance(message.content, str):
            continue
        blocks: list[dict[str, Any]] = []
        for block in message.content:
            key = {"tool_use": "id", "tool_result": "tool_use_id"}.get(block.get("type", ""))
            if key is None:
                blocks.append(block)
                continue
            old_id = str(block.get(key, ""))
            if key == "id" or old_id not in ids:
                ids[old_id] = f"call{count:05d}"
                count += 1
            portable = {k: v for k, v in block.items() if k != "extra_content"}
            portable[key] = ids[old_id]
            blocks.append(portable)
        message.content = blocks


def merge_stream_tool_call_delta(
    tc_acc: dict[int, dict[str, Any]], tc_delta: Mapping[str, Any]
) -> None:
    """Accumulate one OpenAI-compatible streamed tool-call delta into ``tc_acc``."""
    raw_idx = tc_delta.get("index", 0)
    idx = raw_idx if isinstance(raw_idx, int) else 0
    if idx not in tc_acc:
        tc_acc[idx] = {"id": "", "name": "", "args": [], "extra_content": {}}
    extra = extract_extra_content(tc_delta)
    if extra:
        tc_acc[idx]["extra_content"].update(extra)
    if tc_delta.get("id"):
        tc_acc[idx]["id"] = tc_delta["id"]
    fn = tc_delta.get("function")
    if isinstance(fn, dict):
        if fn.get("name"):
            tc_acc[idx]["name"] = fn["name"]
        if fn.get("arguments"):
            tc_acc[idx]["args"].append(fn["arguments"])


def tool_use_history_block(tool_call: ToolCall) -> dict[str, Any]:
    """Serialize a ``ToolCall`` into an assistant ``tool_use`` history block."""
    block: dict[str, Any] = {
        "type": "tool_use",
        "id": tool_call.id,
        "name": tool_call.name,
        "input": tool_call.input,
    }
    if tool_call.extra_content:
        block["extra_content"] = dict(tool_call.extra_content)
    return block
