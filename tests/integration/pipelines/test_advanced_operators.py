# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import json

import pytest

from corsi.kernel.assembly import create_run
from corsi.kernel.recipe import normalize_recipe
from tests.integration.pipelines.advanced_pipeline import advanced_config
from tests.integration.pipelines.advanced_pipeline import Target

pytestmark = pytest.mark.usefixtures("local_component_checks")


@pytest.mark.usefixtures("direct_evaluation")
def test_probe_rejection_skips_candidate_val(recipe_config, tmp_path):
    config = advanced_config(recipe_config)
    config["orchestrator"]["operators"]["filter"]["config"]["min_gain"] = 2
    with create_run(normalize_recipe(config, base_dir=tmp_path), run_dir=tmp_path / "run") as run:
        result = run.run()
    assert result["attempts"][0]["terminal"]["event"]["status"] == "rejected_filter"
    calls = [
        json.loads(line) for line in (tmp_path / "run/target-calls.jsonl").read_text().splitlines()
    ]
    assert len(calls) == 4
    assert sum(call["task"] == "val" for call in calls) == 1


@pytest.mark.usefixtures("direct_evaluation")
def test_repeated_rejected_candidate_is_deduplicated_without_new_evaluations(
    recipe_config, tmp_path
):
    config = advanced_config(recipe_config)
    config["loop"]["max_attempts"] = 2
    config["orchestrator"]["operators"]["gate"]["config"]["max_cost"] = 0
    with create_run(normalize_recipe(config, base_dir=tmp_path), run_dir=tmp_path / "run") as run:
        result = run.run()
    statuses = [item["terminal"]["event"]["status"] for item in result["attempts"]]
    assert statuses == ["rejected_gate", "rejected_filter"]
    assert "Repeated change" in result["attempts"][1]["terminal"]["event"]["reason"]
    assert result["usage"]["known_tokens"] == 120
    assert len((tmp_path / "run/target-calls.jsonl").read_text().splitlines()) == 6
    inputs = [json.loads(line) for line in (tmp_path / "model.jsonl").read_text().splitlines()]
    history = json.loads(inputs[-1][1]["content"])["history"]
    assert history[0]["reason"] == "rejected_gate"
    assert "target_cost=" not in json.dumps(history)


@pytest.mark.usefixtures("direct_evaluation")
def test_diagnosis_uses_shared_budget_before_mutation(recipe_config, tmp_path):
    config = advanced_config(recipe_config)
    config["loop"]["budget"]["token_limit"] = 30
    with create_run(normalize_recipe(config, base_dir=tmp_path), run_dir=tmp_path / "run") as run:
        result = run.run()
    assert result["reason"] == "budget_exhausted"
    assert result["usage"]["known_tokens"] == 30
    assert len((tmp_path / "model.jsonl").read_text().splitlines()) == 1
    assert len((tmp_path / "run/target-calls.jsonl").read_text().splitlines()) == 2


@pytest.mark.usefixtures("direct_evaluation")
def test_basic_and_advanced_share_measurement_contract(recipe_config, tmp_path):
    for name, expected_calls, expected_tokens in (("basic", 4, 30), ("advanced", 6, 60)):
        config = advanced_config(recipe_config)
        # No-change accounting and repeated attempts have separate regressions.
        config["loop"]["max_attempts"] = 1
        config["worker"]["client"]["config"] = dict(log=f"{name}-model.jsonl")
        if name == "basic":
            config["orchestrator"]["operators"] = recipe_config["orchestrator"]["operators"]
        directory = tmp_path / name
        with create_run(normalize_recipe(config, base_dir=tmp_path), run_dir=directory) as run:
            result = run.run()
        statuses = [item["terminal"]["event"]["status"] for item in result["attempts"]]
        assert statuses == ["promoted"]
        assert len(result["versions"]) == 2
        calls = (directory / "target-calls.jsonl").read_text().splitlines()
        assert len(calls) == expected_calls
        assert result["usage"]["known_tokens"] == expected_tokens


def test_failed_probe_is_attempt_failure_not_a_low_score_rejection(recipe_config, tmp_path):
    config = advanced_config(recipe_config)
    config["target"]["adapter"].update(module=__name__, name="FailingProbeTarget")
    with create_run(normalize_recipe(config, base_dir=tmp_path), run_dir=tmp_path / "run") as run:
        result = run.run()
    event = result["attempts"][0]["terminal"]["event"]
    assert event["status"] == "failed"
    assert "Train probe failed" in event["reason"]
    calls = [
        json.loads(line) for line in (tmp_path / "run/target-calls.jsonl").read_text().splitlines()
    ]
    assert len(calls) == 4
    assert sum(call["task"] == "val" for call in calls) == 1


class FailingProbeTarget(Target):
    def execute(self, snapshot_id, task, *, timeout):
        from corsi.substrate.evaluation.evaluator import AdapterError

        result = super().execute(snapshot_id, task, timeout=timeout)
        if task.split == "train" and result["output"] == 2:
            raise AdapterError("probe facility failure", retryable=False)
        return result
