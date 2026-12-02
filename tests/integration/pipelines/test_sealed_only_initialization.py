# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Only zero-search frozen evaluation may initialize without a Gate split."""

import pytest

from corsi.kernel.assembly import RunConflict, create_run, resume_run
from tests.support.recipe import resolve
from corsi.substrate.configuration import fields
from tests.support.recipe_components import Benchmark


def configure(recipe_config, *, attempts, splits):
    recipe_config["loop"]["max_attempts"] = attempts
    recipe_config["evaluation"]["benchmark"] = dict(
        module=__name__, name="SplitBenchmark", config=dict(splits=splits)
    )
    return recipe_config


def test_zero_search_sealed_only_runs_and_resumes_without_gate_or_worker(recipe_config, tmp_path):
    recipe = resolve(configure(recipe_config, attempts=0, splits=["sealed"]), tmp_path)
    directory = tmp_path / "run"
    with create_run(recipe, run_dir=directory) as run:
        with pytest.raises(ValueError, match="evaluate_frozen"):
            run.run()
        with pytest.raises(ValueError, match="no Validation tasks"):
            run.evaluate(run.root_id, "gate", evaluation_id="invalid-gate")
        result = run.evaluate_frozen()
        assert result["reason"] == "evaluation_only"
        assert result["selected_version"] == run.root_id
        assert result["attempts"] == []
    with resume_run(directory) as run:
        assert run.evaluate_frozen() == result
    assert not (tmp_path / "model.jsonl").exists()
    from corsi.substrate.reporting import read_report

    evaluations = read_report(directory)["evaluations"]
    assert len(evaluations) == 1 and evaluations[0]["split"] == "test"


@pytest.mark.parametrize(
    "attempts,splits",
    [
        (1, ["sealed"]),
        (1, ["train", "sealed"]),
        (1, ["gate", "sealed"]),
        (0, []),
        (0, ["train", "sealed"]),
    ],
)
def test_search_requirements_are_not_relaxed(recipe_config, tmp_path, attempts, splits):
    recipe = resolve(configure(recipe_config, attempts=attempts, splits=splits), tmp_path)
    with pytest.raises(RunConflict, match="required task splits"):
        with create_run(recipe, run_dir=tmp_path / "run"):
            pass


class SplitBenchmark(Benchmark):
    @classmethod
    def normalize_config(cls, config, *, base_dir):
        from corsi.compatibility import SPLITS

        value = fields(config, dict(splits=["test"]))
        value["splits"] = [SPLITS.get(split, split) for split in value["splits"]]
        return value

    @classmethod
    def prepare(cls, config, context):
        public = context.write_json("public/input.json", {"value": 1})
        private = context.write_json("private/answer.json", {"answer": 1})
        return dict(
            schema_version=1,
            tasks=[
                dict(
                    task_id=split,
                    content_id="content-" + split,
                    split=split,
                    public_input={"data": public},
                )
                for split in config["splits"]
            ],
            public_artifacts=[public],
            private_artifacts=[private],
            conditions=dict(
                grader_id=cls.grader_id,
                runtime_id=cls.runtime_id,
                metrics=cls.metrics,
                failure_scores=None,
                execution={},
                grading={"answer": private},
            ),
        )
