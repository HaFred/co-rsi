# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Resume OPRO across durable proposal, Filter and Train result boundaries."""

import pytest

from corsi.kernel.assembly import create_run, resume_run
from corsi.kernel.recipe import normalize_recipe
from corsi.views.reporting import read_report
from tests.integration.pipelines.opro_recipe import opro_recipe

pytestmark = pytest.mark.usefixtures("direct_evaluation")


@pytest.mark.parametrize("boundary", ["optimize:committed", "opro:filtered", "opro:scored"])
def test_opro_resume_reuses_model_filter_and_train_evidence(recipe_config, tmp_path, boundary):
    config = opro_recipe(recipe_config, tmp_path)
    config["loop"]["max_attempts"] = 1
    config["orchestrator"]["config"]["candidate_count"] = 2
    directory = tmp_path / "run"

    def interrupt(label):
        if label == boundary:
            raise RuntimeError("interrupted OPRO")

    with create_run(normalize_recipe(config, base_dir=tmp_path), run_dir=directory) as run:
        initial = run.root_id
        run._kernel.checkpoint = interrupt
        with pytest.raises(RuntimeError, match="interrupted OPRO"):
            run.run()
    before = read_report(directory)
    with resume_run(directory) as run:
        result = run.run()
        assert result["selected_version"] == initial
        assert result["selected_evaluation"]["evaluation_id"] == "opro:initial-train"
    after = read_report(directory)
    assert after["usage"]["known_tokens"] == 60
    assert after["evaluations"][:len(before["evaluations"])] == before["evaluations"]
    assert len(after["evaluations"]) == 2
    assert len((tmp_path / "model.jsonl").read_text().splitlines()) == 2
    assert len((directory / "target-calls.jsonl").read_text().splitlines()) == 2


def test_opro_uses_complete_candidate_train_report_when_budget_stops(recipe_config, tmp_path):
    config = opro_recipe(recipe_config, tmp_path)
    directory = tmp_path / "run"
    evaluation_id = "attempt-0-candidate-2:candidate-train"
    with create_run(normalize_recipe(config, base_dir=tmp_path), run_dir=directory) as run:
        kernel = run._kernel
        stop = kernel._stop

        def stop_after_measurement():
            return "budget_exhausted" if kernel.archive.evaluation(evaluation_id) else stop()

        kernel._stop = stop_after_measurement
        result = run.run()
        assert result["reason"] == "budget_exhausted"
        assert result["selected_evaluation"]["evaluation_id"] == evaluation_id
        assert result["attempts"][2]["terminal"]["event"]["status"] == "evaluated"
        assert result["selected_version"] != run.root_id
    with resume_run(directory) as resumed:
        assert resumed.run() == result
