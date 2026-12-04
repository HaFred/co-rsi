# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Experiment selection, composition, and configurable stage boundaries."""

from functools import partial

import pytest

from corsi.run.experiment import load_legacy_experiment as load_experiment
from tests.run.experiment_configurations import write_config as _write_config

write_config = partial(_write_config, legacy=True)


@pytest.mark.parametrize(
    "override",
    [
        dict(training=dict(num_epochs=1, batch_size=8)),
        dict(evolution=dict(search=dict(typo=True))),
        dict(evolution=dict(editable_components=["code"])),
        dict(evolution=dict(modules=dict(instruction=["prompts/alternate.md"]))),
    ],
)
def test_conflicting_schedule_unknown_parameters_and_resource_scope_rejected(tmp_path, override):
    config = tmp_path / "invalid.yaml"
    with pytest.raises(ValueError):
        write_config(config, method="gepa", overrides=override)
        load_experiment(config)


@pytest.mark.parametrize(
    "method,stage,schema", [("ahe", "gate", 1), ("ace", "select", 2), ("ace", "gate", 1)]
)
def test_experiment_rejects_explicit_unused_or_fixed_stage(tmp_path, method, stage, schema):
    import yaml

    from tests.run.experiment_configurations import entry

    path = tmp_path / "method.yaml"
    patch = {"orchestrator": {"operators": {stage: {"use": "simple_hillclimb_gate"}}}}
    if schema == 1:
        write_config(path, method=method, overrides=patch)
    else:
        path.write_text(yaml.safe_dump(dict(entry(method=method), overrides=patch)))
    with pytest.raises(ValueError, match=rf"orchestrator.operators.{stage}"):
        load_experiment(path)


def test_native_method_discards_inherited_default_stages_but_checks_local_ones(tmp_path):
    import yaml

    base = write_config(tmp_path / "base.yaml", method="component")
    native = write_config(tmp_path / "native.yaml", method="ace")
    policy = yaml.safe_load(native.read_text())["evolution"]
    patch = {"extends": base.name, "training": None, "evolution": policy}
    native.write_text(yaml.safe_dump(patch))
    assert set(load_experiment(native)["config"]["orchestrator"]["operators"]) == {
        "rollout",
        "diagnose",
        "optimize",
        "filter",
    }
    patch["orchestrator"] = {"operators": {"select": {"use": "greedy_best"}}}
    native.write_text(yaml.safe_dump(patch))
    with pytest.raises(ValueError, match="orchestrator.operators.select"):
        load_experiment(native)


def test_composed_experiment_overrides_selected_recipe_threshold(tmp_path):
    from pathlib import Path

    import yaml

    from corsi.run.native_methods import method_recipe
    from tests.run.experiment_configurations import entry

    document = entry(method="gepa")
    method = yaml.safe_load(Path(document["method"]).read_text())
    method["recipe"] = "gepa.yaml"
    method_path = tmp_path / "method.yaml"
    method_path.write_text(yaml.safe_dump(method))
    template = method_recipe("gepa")
    template["orchestrator"]["config"]["max_metric_calls"] = 12
    recipe_path = tmp_path / "gepa.yaml"
    recipe_path.write_text(yaml.safe_dump(template))
    document["method"] = method_path.name
    document["overrides"] = {"orchestrator": {"config": {"max_metric_calls": 13}}}
    experiment_path = tmp_path / "experiment.yaml"
    experiment_path.write_text(yaml.safe_dump(document))
    resolved = load_experiment(experiment_path)
    assert resolved["config"]["orchestrator"]["config"]["max_metric_calls"] == 13
    assert "search" not in resolved["config"]["evolution"]
    assert resolved["sources"][-1]["path"] == str(recipe_path.resolve())


def test_zero_attempt_search_assembles_only_frozen_evaluation(tmp_path):
    from corsi.kernel.recipe import normalize_recipe
    from corsi.run.experiment import plan_experiment
    from tests.run.experiment_configurations import configuration, write_single_config

    document = configuration(
        method="gepa",
        mode="evolution",
        dataset="sampled",
        overrides={
            "benchmark": {"config": {"counts": {"train": 1, "val": 1, "test": 1}}},
            "loop": {"max_attempts": 0},
        },
    )
    assert document["evolution"]["strategy"] == "gepa"
    document["agent"]["worker"] = {"backend": "absent-worker"}
    document["recipe"] = "absent-method.yaml"
    path = tmp_path / "evaluation.yaml"
    write_single_config(path, document)

    plan = plan_experiment(path, tmp_path / "input", operation="evaluate")
    recipe = normalize_recipe(plan["recipe"], base_dir=plan["base_dir"], components=False).config
    assert recipe["loop"]["max_attempts"] == 0
    assert recipe["worker"] is None
    assert recipe["orchestrator"] == dict(use="evaluation", operators={}, config={})
