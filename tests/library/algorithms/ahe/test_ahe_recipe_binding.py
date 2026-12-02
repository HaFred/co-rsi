# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Check the AHE fixed Gate and rollout overrides."""

import pytest
import yaml
from corsi.run.experiment import load_experiment, plan_experiment
from tests.support.paths import PROJECT

ROOT = PROJECT / "experiments"


def test_jiuwen_ahe_compatibility_keeps_custom_operator_bindings_visible(tmp_path):
    source = ROOT / "harness-method-comparison" / "jiuwenswarm-searchqa-ahe.yaml"
    config = yaml.safe_load(source.read_text())
    operators = config["orchestrator"]["operators"]
    path = tmp_path / "derived-ahe.yaml"
    config["name"] = "derived-ahe"
    config["benchmark"]["counts"] = {"train": 2, "val": 1, "test": 1}
    operators["gate"] = {"use": "ahe_attribution_gate", "config": {}}
    plan = plan_experiment(path, tmp_path / "prepared", frozen=load_experiment(
        path, content=yaml.safe_dump(config).encode()
    ))
    flow = plan["recipe"]["orchestrator"]
    assert flow["operators"]["rollout"] == {"use": "full_or_random_sampler"}
    assert "gate" not in flow["operators"]
    operators["gate"] = {"use": "simple_hillclimb_gate"}
    with pytest.raises(ValueError, match="gate.*fixed"):
        load_experiment(path, content=yaml.safe_dump(config).encode())
    del operators["gate"]
    operators["rollout"]["config"] = {"batch_size": 2, "num_epochs": 1, "seed": 42}
    resolved = load_experiment(path, content=yaml.safe_dump(config).encode())
    assert resolved["config"]["orchestrator"]["operators"]["rollout"] == operators["rollout"]
