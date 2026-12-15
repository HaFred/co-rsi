# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Cassette-derived Chat Completions and Responses wire payload builders."""

from __future__ import annotations

import copy
import functools
import json
from collections.abc import Mapping
from typing import Any

from tests.support.paths import PROJECT
from tests.support.replay.cassette import Cassette


@functools.cache
def _chat_json_envelope() -> dict[str, Any]:
    cassette = Cassette.load(PROJECT / "tests/cassettes/agents/liteagent_shell_roundtrip.jsonl")
    return copy.deepcopy(cassette.interactions[1].response["body_json"])


@functools.cache
def _chat_sse_envelopes() -> tuple[dict[str, Any], dict[str, Any]]:
    cassette = Cassette.load(PROJECT / "tests/cassettes/gateways/chat_tool_roundtrip.jsonl")
    chunks = cassette.interactions[1].response["sse_chunks"]
    delta_chunk = json.loads(chunks[0].removeprefix("data: ").strip())
    finish_chunk = json.loads(chunks[1].removeprefix("data: ").strip())
    return delta_chunk, finish_chunk


@functools.cache
def _responses_sse_envelopes() -> dict[str, dict[str, Any]]:
    cassette = Cassette.load(PROJECT / "tests/cassettes/gateways/responses_tool_roundtrip.jsonl")
    by_type: dict[str, dict[str, Any]] = {}
    for interaction in cassette.interactions:
        for chunk in interaction.response["sse_chunks"]:
            payload = json.loads(chunk.removeprefix("data: ").strip())
            event_type = payload.get("type")
            if event_type == "response.output_item.done":
                item_type = payload["item"]["type"]
                by_type[f"output_item:{item_type}"] = payload
            elif event_type in {"response.created", "response.completed"}:
                by_type[event_type] = payload
    return by_type


def chat_json_response(
    *,
    message: Mapping[str, Any],
    finish_reason: str = "stop",
    usage: Mapping[str, Any] | None = None,
    model: str | None = None,
    response_id: str | None = None,
) -> dict[str, Any]:
    """Build a Chat Completions JSON response derived from the committed cassette."""
    response = copy.deepcopy(_chat_json_envelope())
    response["choices"][0]["message"] = copy.deepcopy(dict(message))
    response["choices"][0]["finish_reason"] = finish_reason
    if usage is not None:
        response["usage"] = copy.deepcopy(dict(usage))
    if model is not None:
        response["model"] = model
    if response_id is not None:
        response["id"] = response_id
    return response


def chat_sse_frame(
    *,
    delta: Mapping[str, Any],
    finish_reason: str | None = None,
    usage: Mapping[str, Any] | None = None,
    model: str | None = None,
    response_id: str | None = None,
) -> str:
    """Build a single Chat Completions SSE `data:` frame derived from the committed cassette."""
    delta_template, finish_template = _chat_sse_envelopes()
    template = finish_template if usage is not None else delta_template
    chunk = copy.deepcopy(template)
    chunk["choices"][0]["delta"] = copy.deepcopy(dict(delta))
    chunk["choices"][0]["finish_reason"] = finish_reason
    if usage is not None:
        chunk["usage"] = copy.deepcopy(dict(usage))
    else:
        chunk.pop("usage", None)
    if model is not None:
        chunk["model"] = model
    if response_id is not None:
        chunk["id"] = response_id
    return f"data: {json.dumps(chunk, ensure_ascii=False)}\n\n"


def chat_sse_chunks(response_body: Mapping[str, Any]) -> list[str]:
    """Convert a Chat Completions JSON payload into cassette-shaped SSE chunks."""
    choice = response_body["choices"][0]
    delta = copy.deepcopy(dict(choice["message"]))
    if "tool_calls" in delta and delta["tool_calls"]:
        delta["tool_calls"] = [
            tool if "index" in tool else {**tool, "index": idx}
            for idx, tool in enumerate(delta["tool_calls"])
        ]
    model = response_body.get("model")
    response_id = response_body.get("id")
    return [
        chat_sse_frame(delta=delta, finish_reason=None, model=model, response_id=response_id),
        chat_sse_frame(
            delta={},
            finish_reason=choice.get("finish_reason"),
            usage=response_body.get("usage"),
            model=model,
            response_id=response_id,
        ),
        "data: [DONE]\n\n",
    ]


def responses_sse_events(
    *,
    text: str = "answer",
    call: tuple[str, Any] | None = None,
    usage: Mapping[str, Any] | None = None,
    response_id: str | None = None,
    item_id: str | None = None,
    call_id: str | None = None,
) -> list[str]:
    """Build Responses API SSE events derived from the committed cassette."""
    envelopes = _responses_sse_envelopes()
    created = copy.deepcopy(envelopes["response.created"])
    completed = copy.deepcopy(envelopes["response.completed"])
    if response_id is not None:
        created["response"]["id"] = response_id
        completed["response"]["id"] = response_id
    if usage is not None:
        completed["response"]["usage"] = copy.deepcopy(dict(usage))

    if call is not None:
        item_done = copy.deepcopy(envelopes["output_item:function_call"])
        item = item_done["item"]
        item["name"] = call[0]
        item["arguments"] = json.dumps(call[1])
        if item_id is not None:
            item["id"] = item_id
        if call_id is not None:
            item["call_id"] = call_id
    else:
        item_done = copy.deepcopy(envelopes["output_item:message"])
        item = item_done["item"]
        item["content"] = [{"type": "output_text", "text": text}]
        if item_id is not None:
            item["id"] = item_id

    return [f"data: {json.dumps(event, ensure_ascii=False)}\n\n" for event in (created, item_done, completed)]


def responses_sse_bytes(**kwargs: Any) -> bytes:
    """Encode cassette-derived Responses API SSE events as UTF-8 bytes."""
    return "".join(responses_sse_events(**kwargs)).encode("utf-8")


def responses_wire_events(*values: Mapping[str, Any]) -> bytes:
    """Encode custom Responses API event dicts into SSE wire bytes."""
    return b"".join(b"data: " + json.dumps(value).encode("utf-8") + b"\n\n" for value in values)
