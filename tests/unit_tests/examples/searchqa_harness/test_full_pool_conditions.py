# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Published SearchQA full-pool comparison conditions."""

import pytest

from corsi.run.experiment import load_experiment
from tests.support.paths import PROJECT

ROOT = PROJECT / "examples/searchqa_harness/variants/liteagent-full"


@pytest.mark.parametrize("method", ["gepa", "opro"])
def test_searchqa_full_pool_method_defaults(method):
    config = load_experiment(
        ROOT / f"liteagent-searchqa-{method}-full.yaml"
    )["config"]
    assert config["evaluation"]["benchmark"]["config"]["counts"] == dict(train="all", val="all", test="all")
    assert config["loop"]["max_attempts"] == 3
    assert config["loop"]["budget"]["token_limit"] is None
    assert "search" not in config["scope"]
    if method == "opro":
        return
    algorithm = config["orchestrator"]["config"]
    assert "max_iterations" not in algorithm and "max_steps" not in algorithm
