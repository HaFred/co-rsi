# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""External request authority, independent of candidate traces and preferences."""

import http.client
import json
import urllib.request

import pytest

from corsi.agents.miniagent.profiles.benchmark_runtime.model_gateway import Gateway
from corsi.substrate.sandbox.model_gateway import Gateway as StandaloneGateway
from tests.support.codex_provider import provider as wire_provider
from tests.support.gateway_provider import body, call, server
from tests.support.miniagent_http import provider


def test_standalone_model_gateway_preserves_upstream_path_prefix(tmp_path):
    response = json.dumps(
        {
            "choices": [{"finish_reason": "stop"}],
            "usage": {"prompt_tokens": 4, "completion_tokens": 2, "total_tokens": 6},
        }
    ).encode()
    with wire_provider([response]) as (url, requests):
        base_url = f"{url.removesuffix('/v1')}/tenant/openai/v1/"
        gateway = StandaloneGateway(
            dict(
                llm=dict(base_url=base_url, api_key="fixture", model_name="fixture", max_tokens=16),
                timeout=5,
                max_calls=1,
            ),
            tmp_path / "audit.json",
        )
        status, _ = gateway.invoke(dict(messages=[]))

    assert status == 200 and [path for path, _ in requests] == ["/tenant/openai/v1/chat/completions"]


@pytest.mark.parametrize(
    "fault,kind,stage",
    [
        ("timeout", "timeout", "response_headers"),
        ("connection", "transport", "request"),
        ("json", "invalid_json", "response_json"),
        ("partial", "http_protocol", "response_body"),
    ],
)
def test_transport_diagnostics_are_safe_and_usage_remains_unknown(
    tmp_path, monkeypatch, fault, kind, stage
):
    secret = "gateway-diagnostic-secret"

    class Response:
        status = 200

        @staticmethod
        def read(limit):
            if fault == "partial":
                raise http.client.IncompleteRead(secret.encode())
            return ("not JSON " + secret).encode()

    class Connection:
        def __init__(self, *args, **kwargs):
            pass

        @staticmethod
        def request(*args):
            if fault == "connection":
                raise ConnectionError(secret)

        @staticmethod
        def getresponse():
            if fault == "timeout":
                raise TimeoutError(secret)
            return Response()

        def close(self):
            pass

    monkeypatch.setattr(http.client, "HTTPConnection", Connection)
    gateway = Gateway(
        dict(
            llm=dict(
                model_name="fixed",
                max_tokens=512,
                api_key=secret,
                base_url="http://unused.invalid/v1",
            ),
            max_calls=3,
            timeout=10,
        ),
        tmp_path / "audit.json",
    )
    status, response = gateway.invoke(body())
    record = gateway.audit["records"][0]
    assert status == 502 and gateway.audit["stopped"]
    assert (
        record["usage"] is None and record["error_kind"] == kind and record["error_stage"] == stage
    )
    assert record["elapsed_ms"] >= 0
    if fault in ("json", "partial"):
        assert record["status_code"] == 200
    assert secret not in json.dumps(gateway.audit) and secret.encode() not in response
    with pytest.raises(ValueError):
        gateway.invoke(body())
    assert len(gateway.audit["records"]) == 1


def test_gateway_forces_model_options_meters_and_caps_requests(tmp_path):
    with provider() as (llm, requests), server(tmp_path, llm) as (gateway, url):
        call(url, body())
        assert len(requests) == 1
        assert requests[0]["model"] == "fixed-task" and requests[0]["max_tokens"] == 512
        assert requests[0]["reasoning_effort"] == "high"
        with pytest.raises(urllib.error.HTTPError) as error:
            call(url, body())
        assert error.value.code == 403 and len(requests) == 1
        audit = json.loads((tmp_path / "audit.json").read_bytes())
        assert audit["records"][0]["usage"] == dict(
            prompt_tokens=4, completion_tokens=2, total_tokens=6
        )
        assert audit["violations"] and audit["stopped"]
        assert llm["api_key"] not in json.dumps(audit)


@pytest.mark.parametrize("fault", ["filter", "length"])
def test_provider_failure_stops_even_if_candidate_ignores_it(tmp_path, fault):
    def transform(response):
        if fault == "unknown":
            response.pop("usage")
        else:
            response["choices"][0]["finish_reason"] = (
                "content_filter" if fault == "filter" else "length"
            )

    with (
        provider(transform=transform) as (llm, requests),
        server(tmp_path, llm, max_calls=3) as (gateway, url),
    ):
        call(url, body())
        with pytest.raises(urllib.error.HTTPError):
            call(url, body())
        assert len(requests) == 1 and gateway.audit["records"][0]["error"]


@pytest.mark.parametrize(
    "data", [body(stream=True), body(n=2), body(base_url="http://outside"), body(user="routing")]
)
def test_unmetered_paths_and_request_modes_denied(tmp_path, data):
    with provider() as (llm, requests), server(tmp_path, llm) as (gateway, url):
        with pytest.raises(urllib.error.HTTPError):
            call(url, data)
        assert not requests and gateway.audit["violations"]


def test_shared_missing_usage_warns_without_resetting_call_limit(tmp_path):
    from corsi.substrate.sandbox.model_gateway import Gateway as SharedGateway

    def transform(response):
        response.pop("usage")

    with (
        provider(transform=transform) as (llm, requests),
        server(tmp_path, llm, max_calls=2, gateway_class=SharedGateway) as (gateway, url),
    ):
        call(url, body())
        call(url, body())
        assert len(requests) == 2 and not gateway.audit["stopped"]
        assert all(
            row["warning"] == "usage_unknown" and row["usage"] is None and row["error"] is None
            for row in gateway.audit["records"]
        )
        with pytest.raises(urllib.error.HTTPError):
            call(url, body())
        assert len(requests) == 2


def test_c_gateway_preserves_strict_unknown_usage_policy(tmp_path):
    def transform(response):
        response.pop("usage")

    with (
        provider(transform=transform) as (llm, requests),
        server(tmp_path, llm, max_calls=2) as (gateway, url),
    ):
        call(url, body())
        assert gateway.audit["stopped"]
        assert gateway.audit["records"][0]["usage"] is None
        with pytest.raises(urllib.error.HTTPError):
            call(url, body())
        assert len(requests) == 1
