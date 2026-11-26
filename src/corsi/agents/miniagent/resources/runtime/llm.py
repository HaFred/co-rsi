# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Exchange Responses events with the assigned gateway and preserve replay items."""

import httpx
from openjiuwen.core.foundation.llm.utils.responses_utils import (
    ResponsesStreamParser,
    build_headers,
    build_request_body,
    convert_messages,
    iter_sse_events,
    message_from_stream_chunk,
    raise_for_http_error,
)


async def invoke_responses(client_config, model_name, messages, tools, history, captured):
    body = build_request_body(model=model_name, messages=messages, tools=tools)
    if history:
        body["input"] = responses_input(messages, history)
    body["stream"] = True
    url = f"{client_config.api_base.rstrip('/')}/responses"
    async with httpx.AsyncClient(timeout=client_config.timeout, trust_env=False) as client:
        response = await client.post(url, json=body, headers=build_headers(access_token=client_config.api_key))
    raise_for_http_error(response)
    parser = ResponsesStreamParser(model_name=model_name)
    combined = None
    output = None
    for event in iter_sse_events(response.iter_lines()):
        chunk = parser.parse(event)
        if chunk is not None:
            combined = combined + chunk if combined is not None else chunk
        if event.get("type") == "response.completed":
            output = event["response"]["output"]
    if output is None:
        raise ValueError("MiniAgent gateway returned no completed Responses event")
    message = message_from_stream_chunk(combined)
    if captured is not None:
        captured.extend(output)
    return message


def responses_input(messages, history):
    # Match newest first, consuming each recorded turn once. Hooks can
    # rebuild ordinary dictionaries, and repeated assistant text is valid.
    remaining = list(history)
    restored = {}
    for index in range(len(messages) - 1, -1, -1):
        message = messages[index]
        if message.get("role") != "assistant":
            continue
        call_ids = {call.get("id") for call in message.get("tool_calls") or []}
        for entry in range(len(remaining) - 1, -1, -1):
            original, items = remaining[entry]
            original_ids = {call.get("id") for call in original.get("tool_calls") or []}
            if message == original or call_ids & original_ids:
                restored[index] = items
                remaining.pop(entry)
                break

    replay = []
    for index, message in enumerate(messages):
        previous = restored.get(index)
        if previous is None:
            replay.extend(convert_messages([message])[1])
            continue

        # A hook can revise tool calls. Keep opaque items in provider order
        # and match each effective call with the result the loop will send.
        calls = {
            item["call_id"]: item for item in convert_messages([message])[1]
            if item.get("type") == "function_call"
        }
        for item in previous:
            if item.get("type") != "function_call":
                replay.append(item)
                continue
            effective = calls.pop(item.get("call_id"), None)
            if effective is not None:
                unchanged = all(item.get(key) == value for key, value in effective.items())
                replay.append(item if unchanged else effective)
        replay.extend(calls.values())
    return replay
