# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""LiteAgent integration scenes and an alternate instruction seed."""

from dataclasses import replace

import pytest

from corsi.adapters.benchmarks.registry import BENCHMARKS
from corsi.agents.registry import HARNESSES


@pytest.fixture
def offline_scene(monkeypatch):
    monkeypatch.setitem(
        HARNESSES,
        "liteagent",
        replace(HARNESSES["liteagent"], target="tests.agents.liteagent.local_execution:LocalMethodTarget"),
    )
    from tests.adapters.benchmarks.synthetic_splits import LocalMethodBenchmark

    for name in ("searchqa", "hotpotqa"):
        monkeypatch.setitem(BENCHMARKS, name, LocalMethodBenchmark(**vars(BENCHMARKS[name])))
    from tests.run.synthetic_benchmark_plan import synthetic_source_plan

    synthetic_source_plan(monkeypatch)


def materialize_alternate(destination, **options):
    import yaml

    from corsi.agents.liteagent import materialize_benchmark

    root = materialize_benchmark(destination, **options)
    (root / "prompts/system.md").rename(root / "prompts/alternate.md")
    config = yaml.safe_load((root / "agent.yaml").read_text())
    config["prompts"]["system"] = "prompts/alternate.md"
    (root / "agent.yaml").write_text(yaml.safe_dump(config))
    return root
