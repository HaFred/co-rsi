# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Shared test components for codex provider."""

import base64
import threading
from contextlib import contextmanager
from http.server import ThreadingHTTPServer

from tests.support.replay import (
    dynamic_replay_server,
    responses_sse_bytes,
    responses_wire_events,
    split_sse_frames,
)


def events(text="answer", call=None):
    return responses_sse_bytes(
        text=text,
        call=call,
        response_id="resp_test",
        item_id="fc_test" if call else "msg_test",
        call_id="call_test",
        usage=dict(
            input_tokens=20,
            output_tokens=3,
            total_tokens=23,
            input_tokens_details=dict(cached_tokens=5),
            output_tokens_details=dict(reasoning_tokens=1),
        ),
    )


def wire_events(*values):
    return responses_wire_events(*values)


@contextmanager
def serve(handler_type, host="127.0.0.1"):
    server = ThreadingHTTPServer((host, 0), handler_type)
    thread = threading.Thread(target=server.serve_forever, kwargs=dict(poll_interval=0.01), daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/v1"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(2)


@contextmanager
def provider(replies, *, host="127.0.0.1"):
    requests = []

    def respond(req):
        requests.append((req.path, req.body))
        raw = replies.pop(0) if replies else events("unexpected")
        if callable(raw):
            return raw
        try:
            frames = split_sse_frames(raw)
        except UnicodeDecodeError:
            return {
                "status": 200,
                "headers": {"content-type": "text/event-stream"},
                "body_b64": base64.b64encode(raw).decode("ascii"),
            }
        return {
            "status": 200,
            "headers": {"content-type": "text/event-stream"},
            "sse_chunks": frames,
        }

    with dynamic_replay_server(respond, host=host, protocol="responses") as srv:
        yield srv.base_url, requests
