# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Adapter protocol authority; actual Docker boundaries have separate tests."""

import asyncio
import base64
import json
import os
import select
import signal
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import httpx
import pytest

from corsi.substrate.sandbox.miniagent import run_task
from tests.support.codex_provider import provider, wire_events


@pytest.mark.parametrize("protocol,endpoint", [
    ("chat_completions", "chat/completions"),
    ("responses", "responses"),
])
def test_miniagent_gateway_routes_and_settles_on_sigterm(tmp_path, protocol, endpoint):
    if protocol == "responses":
        reply = wire_events(
            dict(type="response.created", response=dict(id="fixture")),
            dict(type="response.output_text.delta", delta="answer"),
            dict(type="response.completed", response=dict(
                id="fixture", status="completed", output=[],
                usage=dict(input_tokens=4, output_tokens=2, total_tokens=6),
            )),
        )
        payload = dict(input=[], stream=True)
    else:
        reply = json.dumps(dict(
            choices=[dict(finish_reason="stop", message=dict(role="assistant", content="answer"))],
            usage=dict(prompt_tokens=4, completion_tokens=2, total_tokens=6),
        )).encode()
        payload = dict(messages=[])
    child = """\
import sys
from corsi.substrate.sandbox import miniagent_gateway as gateway

create_gateway, server_type = gateway.model_gateway, gateway.ThreadingHTTPServer
gateway.model_gateway = lambda config, _: create_gateway(config, sys.argv[1])

def listen(_address, handler):
    server = server_type(("127.0.0.1", 0), handler)
    print(server.server_port, flush=True)
    return server

gateway.ThreadingHTTPServer = listen
gateway.main()
"""
    audit_path = tmp_path / "audit.json"
    in_flight, release = threading.Event(), threading.Event()

    def stall(_request):
        in_flight.set()
        release.wait(10)

    with provider([reply, stall]) as (url, requests), ThreadPoolExecutor(max_workers=1) as workers:
        config = dict(
            llm=dict(model_api=protocol, model_name="openai/fixture", api_key="fixture",
                     base_url=url, max_tokens=128),
            max_calls=2, timeout=8,
        )
        with subprocess.Popen(
            [sys.executable, "-c", child, str(audit_path)],
            env=dict(os.environ, CORSI_GATEWAY_CONFIG=json.dumps(config)),
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        ) as process:
            try:
                assert select.select([process.stdout], [], [], 5)[0]
                port = int(process.stdout.readline())

                def request():
                    with httpx.Client(timeout=5, trust_env=False) as client:
                        return client.post(
                            f"http://127.0.0.1:{port}/v1/{endpoint}", json=payload,
                            headers={"Authorization": "Bearer task-local-placeholder"},
                        )

                response = request()
                assert response.status_code == 200
                if protocol == "responses":
                    observed = [
                        json.loads(line[6:])["type"]
                        for line in response.text.splitlines() if line.startswith("data: ")
                    ]
                    assert observed == [
                        "response.created", "response.output_text.delta", "response.completed",
                    ]
                else:
                    assert response.json()["choices"][0]["message"]["content"] == "answer"
                pending = workers.submit(request)
                assert in_flight.wait(3)
                process.send_signal(signal.SIGTERM)
                _, stderr = process.communicate(timeout=4)
                assert process.returncode == 0, stderr
                try:
                    assert pending.result(timeout=3).status_code == 502
                except httpx.RemoteProtocolError:
                    # The worker connection may close once the audit is final.
                    pass
            finally:
                release.set()
                if process.poll() is None:
                    process.kill()
                    process.communicate(timeout=4)
    assert [path for path, _ in requests] == [f"/v1/{endpoint}"] * 2
    audit = json.loads(audit_path.read_text())
    assert not audit["settlement_complete"] and audit["settlement_pending"] == 1
    receipt, interrupted = audit["records"]
    assert receipt["role"] == "primary" and receipt["usage"]["total_tokens"] == 6
    assert interrupted["error_kind"] == "unsettled" and interrupted["usage"] is None


def test_candidate_cannot_forge_usage_or_receive_provider_key(tmp_path, monkeypatch):
    (tmp_path / "agent.yaml").write_text("fixture")
    captured = {}

    class Client:
        @staticmethod
        def execute(request, **kwargs):
            captured.update(request)
            value = dict(
                output="answer",
                steps=[
                    dict(type="model_usage", usage={"total_tokens": 999}),
                    dict(type="message", message="visible"),
                ],
            )
            raw = json.dumps(value).encode()
            logs = b"\x01\x00\x00\x00" + len(raw).to_bytes(4, "big") + raw
            audit = dict(
                records=[
                    dict(
                        usage=dict(prompt_tokens=4, completion_tokens=2, total_tokens=6), error=None
                    )
                ],
                violations=[],
            )
            return dict(
                resources={"task": "fixture"},
                cleanup_confirmed=True,
                result=dict(
                    exit_code=0,
                    timed_out=False,
                    logs=base64.b64encode(logs).decode(),
                    audit={
                        "corsi-gateway-audit.json": base64.b64encode(
                            json.dumps(audit).encode()
                        ).decode()
                    },
                ),
            )

    monkeypatch.setattr("corsi.substrate.sandbox.miniagent.client_from_environment", Client)
    adapter = SimpleNamespace(
        timeout=10,
        llm_config=dict(
            api_key="real-secret", base_url="https://real.invalid", model_name="fixture"
        ),
        max_turns=2,
        enable_file_tools=False,
        container_image="local:test",
    )
    output, steps, usage, error = asyncio.run(
        run_task(
            adapter,
            tmp_path,
            "question",
            dict(run_id="run", execution_id="execution", task_id="task"),
        )
    )
    payload = base64.b64decode(captured["files"]["corsi-task-request.json"]).decode()
    assert "real-secret" not in payload and "real.invalid" not in payload
    assert captured["execution_id"] == "execution"
    assert output == "answer" and error is None
    assert usage.total_tokens == 6 and usage.llm_calls == 1
    assert [step["usage"]["total_tokens"] for step in steps if step["type"] == "model_usage"] == [6]
