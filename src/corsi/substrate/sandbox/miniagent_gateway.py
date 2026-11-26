# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Serve MiniAgent model requests and configured document service calls."""

import hmac
import json
import os
import secrets
import signal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

import httpx

from corsi.adapters.shared.request_options import uses_responses
from corsi.agents.miniagent.profiles.benchmark_runtime.model_gateway import Gateway, handler
from corsi.substrate.sandbox.responses_gateway import ResponsesGateway


def model_protocol(llm):
    return "responses" if uses_responses(
        llm.get("model_api", "auto"), llm.get("model_name", ""),
    ) else "chat_completions"


def client_settings(llm, base_url, token):
    return {
        "base_url": base_url,
        "api_key": token,
        "model_name": llm.get("model_name", "").removeprefix("openai/"),
        "protocol": model_protocol(llm),
        "llm_max_retries": llm.get("llm_max_retries", 1),
    }


def model_gateway(config, audit_path=None):
    llm = dict(config["llm"])
    responses = model_protocol(llm) == "responses"
    llm["model_name"] = llm["model_name"].removeprefix("openai/")
    implementation = ResponsesGateway if responses else Gateway
    path = "/v1/responses" if responses else "/v1/chat/completions"
    return implementation(
        dict(config, llm=llm, role="primary", request_path=path,
             downstream_sse=responses, worker_responses=responses),
        audit_path,
    )


def request_handler(gateway, token):
    model_handler = handler(gateway)
    web = gateway.config.get("web") or {}
    web_routes = {}
    for name, option in (("web_fetch", "fetch_url"), ("web_search", "search_url")):
        address = web.get(option)
        if not address:
            continue
        url = urlsplit(address)
        error = f"Invalid configured web.{option} endpoint"
        hostname = url.hostname
        if not hostname or url.username or url.password:
            raise ValueError(error)
        if url.query or url.fragment:
            raise ValueError(error)
        local_http = url.scheme == "http" and hostname in (
            "localhost", "127.0.0.1", "::1", "host.docker.internal",
        )
        if url.scheme != "https" and not local_http:
            raise ValueError(error)
        web_routes[f"/v1/web/{name}"] = address

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):  # noqa: N802
            header = self.headers.get("Authorization", "").encode()
            if not hmac.compare_digest(header, ("Bearer " + token).encode()):
                self.send_error(403)
                return
            if self.path in web_routes:
                self.document_service(web_routes[self.path])
                return
            if self.path != gateway.config["request_path"]:
                self.send_error(404)
                return
            model_handler.do_POST(self)

        def document_service(self, address):
            try:
                size = int(self.headers.get("Content-Length", 0))
                if not 0 < size <= 1024 * 1024:
                    raise ValueError("Invalid document request size")
                timeout = min(gateway.config["timeout"], 60)
                self.connection.settimeout(timeout)
                request = json.loads(self.rfile.read(size))
                key = web.get("api_key")
                headers = {"Authorization": f"Bearer {key}"} if key else {}
                with httpx.Client(timeout=timeout, trust_env=False) as client:
                    with client.stream("POST", address, json=request, headers=headers) as response:
                        response.raise_for_status()
                        result = bytearray()
                        for chunk in response.iter_bytes():
                            result.extend(chunk)
                            if len(result) > 8 * 1024 * 1024:
                                raise ValueError("Document service response exceeds bound")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(result)))
                self.end_headers()
                self.wfile.write(result)
            except (ValueError, OSError, httpx.HTTPError):
                self.send_error(502, "Document service failed")

    return Handler


def local_gateway(llm, max_calls, timeout, *, web=None, debug_llm_io=False, upstream_stream=False):
    upstream = dict(llm)
    upstream.setdefault("model_name", "")
    upstream["base_url"] = llm.get("base_url") or "https://api.openai.com/v1"
    upstream["api_key"] = llm.get("api_key") or ""
    upstream.setdefault("max_tokens", 4096)
    gateway = model_gateway(dict(
        llm=upstream, max_calls=max_calls, timeout=timeout, web=web,
        debug_llm_io=debug_llm_io, upstream_stream=upstream_stream, retry_upstream_timeout=True,
    ))
    token = secrets.token_urlsafe(32)
    server = ThreadingHTTPServer(("127.0.0.1", 0), request_handler(gateway, token))
    settings = client_settings(llm, f"http://127.0.0.1:{server.server_port}/v1", token)
    return gateway, server, settings


def main():
    config = json.loads(os.environ.pop("CORSI_GATEWAY_CONFIG"))
    gateway = model_gateway(config, "/tmp/corsi-gateway-audit.json")
    stopping = False

    def stop(*_):
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGTERM, stop)
    with ThreadingHTTPServer(
        ("0.0.0.0", 8080), request_handler(gateway, "task-local-placeholder")
    ) as server:
        # Signal delivery must not interrupt a lock acquisition or call
        # shutdown() on the thread serving requests.
        server.timeout = 0.2
        try:
            while not stopping:
                server.handle_request()
        finally:
            gateway.settle(1)


if __name__ == "__main__":
    main()
