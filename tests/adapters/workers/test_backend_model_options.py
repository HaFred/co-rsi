# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""The artifact Worker runs with the published LiteAgent configuration contract."""

import asyncio
from types import SimpleNamespace

from corsi.adapters.workers.native_edit import call_backend
from corsi.agents.liteagent import LiteAgent


def test_worker_applies_supported_backend_model_options(monkeypatch, tmp_path):
    for key, value in {
        "MODEL_NAME": "test-model",
        "OPENAI_API_KEY": "test-key",
        "OPENAI_BASE_URL": "http://unused.invalid",
    }.items():
        monkeypatch.setenv(key, value)
    seen = []

    async def model_free_run(self, prompt, working_dir=None, *, enable_file_tools=False):
        seen.append(self.config)
        assert enable_file_tools and working_dir == tmp_path
        return SimpleNamespace(
            output="done", status="finished", error_message=None, usage={}, trace_events=[]
        )

    monkeypatch.setattr(LiteAgent, "run", model_free_run)
    output, audit = asyncio.run(
        call_backend(
            "liteagent", "Diagnose", tmp_path, tmp_path / "resources", [".diagnosis/REPORT.md"], 30
        )
    )
    assert output == "done" and audit["status"] == "finished"
    assert seen[0]["llm"]["max_tokens"] == 32000
