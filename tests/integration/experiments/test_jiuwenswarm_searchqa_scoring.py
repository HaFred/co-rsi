# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Real JiuwenSwarm SearchQA baseline retains the published scorer."""

import os
import re
import shutil

import pytest
import yaml

from tests.support.benchmark_sources import searchqa_source as searchqa_source_fixture

pytestmark = pytest.mark.skipif(
    not os.environ.get("CORSI_JIUWEN_TASK_IMAGE"),
    reason="Select an explicit native Jiuwen Task image and mount Docker socket",
)


def test_jiuwen_one_question_searchqa_baseline_uses_original_scorer(
    tmp_path, monkeypatch, searchqa_source
):
    from adapters.benchmarks.searchqa import data
    from corsi.run.experiment_run import execute
    from tests.integration.sandbox.jiuwenswarm_broker import jiuwenswarm_broker
    from tests.support.liteagent_http import provider
    from tests.support.paths import PROJECT

    image = os.environ["CORSI_JIUWEN_TASK_IMAGE"]
    definition = data.definition()
    cache = tmp_path / "cache"
    shutil.copytree(searchqa_source, cache / definition["cache_key"])
    fixture = tmp_path / "fixtures"
    fixture.mkdir()
    (fixture / "sitecustomize.py").write_text(
        "from adapters.benchmarks.searchqa import data\n"
        f"data.definition = lambda: {definition!r}\n"
    )
    monkeypatch.syspath_prepend(str(fixture))
    source = PROJECT / "experiments/harness-method-comparison/jiuwenswarm-searchqa-baseline.yaml"
    config = yaml.safe_load(source.read_bytes())
    config["benchmark"]["config"]["counts"] = dict(train=1, val=1, test=1)
    config["agent"]["target"].update(container_image=image, max_turns=1, max_calls=10, timeout=120)
    path = tmp_path / "baseline.yaml"
    path.write_text(yaml.safe_dump(config))
    def answer(response):
        match = re.search(r"test question (\d+)\?", str(model_calls[-1]["messages"]))
        assert match
        response["choices"][0]["message"]["content"] = "alias " + match[1]

    with provider(host="0.0.0.0", transform=answer) as (llm, model_calls):
        with jiuwenswarm_broker(tmp_path, monkeypatch, llm, image=image, timeout=120):
            monkeypatch.setenv("MODEL_NAME", llm["model_name"])
            result, code = execute(
                tmp_path / "run", config=path, offline=True, evaluate_only=True, dataset_cache=cache
            )
        assert len(model_calls) == 1
    assert code == 0 and result["final_complete"] and result["metrics"]["correct"] == 1


__all__ = ["searchqa_source_fixture"]
