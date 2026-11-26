# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Source-preserving SearchQA preparation and two intentionally distinct scorers."""

import json

import yaml

from corsi.adapters.benchmarks.searchqa import data as data
from corsi.run.experiment import load_experiment, prepare_experiment
from tests.support.benchmark_sources import searchqa_source as searchqa_source_fixture


def test_yaml_prepare_compiles_existing_recipe_and_standalone_configuration(
    searchqa_source, tmp_path, monkeypatch
):
    monkeypatch.setenv("WORKER_MODEL_NAME", "offline")
    monkeypatch.setattr(data, "sources", lambda *args, **kwargs: searchqa_source)
    from tests.support.experiment_profiles import fixture_source_plan

    fixture_source_plan(monkeypatch, data.definition(), searchqa_source)
    config = tmp_path / "experiment.yaml"
    from tests.support.experiment_configs import write_config

    write_config(
        config,
        benchmark="searchqa",
        dataset="sampled",
        overrides=dict(benchmark=dict(counts=dict(train=2, val=2, test=3))),
    )
    prepared = prepare_experiment(
        config, tmp_path / "prepared", offline=True, dataset_cache=searchqa_source.parent
    )
    recipe = yaml.safe_load(prepared.read_text())
    assert recipe["evaluation"]["benchmark"]["name"] == "SearchQA"
    assert set(recipe["scope"]["editable"]) == {
        "prompts/system.md",
        "skills/main/SKILL.md",
        "tools/shell.py",
        "runtime/agent.py",
        "agent.yaml",
    }
    assert recipe["loop"]["budget"]["token_limit"] is None
    standalone = load_experiment(prepared.parent / "resolved-experiment.yaml")
    traced = json.loads((prepared.parent / "resolved-experiment.json").read_text())
    assert standalone["config"] == traced["config"] == load_experiment(config)["config"]
    assert standalone["sha256"] == traced["sha256"]
    assert data.verify_dataset(prepared.parent / "dataset/manifest.json")["counts"] == dict(
        train=2, val=2, test=3
    )
    assert not (prepared.parent / "source/dataset").exists()


__all__ = ["searchqa_source_fixture"]
