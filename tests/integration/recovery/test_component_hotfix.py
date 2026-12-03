# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Component-scoped round changes through real Recipe assembly and CLI."""

import json

import pytest

from corsi.kernel.assembly import create_run, resume_run
from corsi.kernel.recipe import normalize_recipe
from corsi.run.hotfix import inspect, submit


@pytest.fixture
def prepared(recipe_config, tmp_path, local_component_checks):
    directory = tmp_path / "run"
    recipe_config["loop"]["max_attempts"] = 2
    recipe = normalize_recipe(recipe_config, base_dir=tmp_path)
    with create_run(recipe, run_dir=directory):
        pass
    return directory


def test_cli_submission_validation_and_component_isolation(prepared, tmp_path, capsys):
    from corsi.cli import main
    from corsi.orchestration.runtime import OrchestrationRuntime
    from corsi.contracts.models import OperatorContext

    patch = tmp_path / "patch.yaml"
    patch.write_text("orchestrator:\n  operators:\n    optimize:\n      config:\n        objective: New direction\n", encoding="utf-8")
    assert main(["hotfix", "--output", str(prepared), "--patch", str(patch)]) == 0
    queued = json.loads(capsys.readouterr().out)
    assert queued["revision"] == 1
    with resume_run(prepared) as run:
        runtime = OrchestrationRuntime(run._kernel)
        runtime.begin_round("default", 0)
        control = run._kernel.round_configuration
        before = control.context("optimize", OperatorContext(call_id="attempt-0"))
        assert before.config["component_revision"] == 1
        assert "component_revision" not in control.context("diagnose", OperatorContext(call_id="attempt-0")).config
        assert run._kernel.operators["optimize"]["config"]["objective"] == "New direction"
        runtime.begin_round("default", 1)
        after = control.context("optimize", OperatorContext(call_id="attempt-1"))
        assert before.config["component_state_dir"] == after.config["component_state_dir"]
    status = inspect(prepared)
    assert len(status["revisions"]) == 1 and len(status["rounds"]) == 2
    with pytest.raises(ValueError, match="only"):
        submit(prepared, {"target": {"source": "replacement"}})
    with pytest.raises(ValueError, match="credential"):
        submit(prepared, {"worker": {"client": {"config": {"api_key": "do-not-save"}}}})
    with pytest.raises(ValueError, match="revision changed"):
        submit(prepared, {"loop": {"max_attempts": 3}}, expected_revision=0)
    assert len(inspect(prepared)["revisions"]) == 1
    assert "do-not-save" not in "".join(p.read_text() for p in (prepared / "hotfix").glob("*.json"))


def test_round_pin_recovery_and_resource_changes_preserve_components(prepared):
    from corsi.orchestration.runtime import OrchestrationRuntime

    with resume_run(prepared) as run:
        runtime = OrchestrationRuntime(run._kernel)
        original = run._kernel.operators["optimize"].copy()
        # An older archive may already have begun a round without a revision pin.
        runtime.start("attempt-0")
        submit(prepared, {"orchestrator": {"operators": {"optimize": {
            "config": {"objective": "After the boundary"}}}}})
        runtime.begin_round("default", 0)
        assert run._kernel.operators["optimize"] == original
    with resume_run(prepared) as run:
        runtime = OrchestrationRuntime(run._kernel)
        runtime.begin_round("default", 0)
        assert run._kernel.operators["optimize"] == original
        runtime.begin_round("default", 1)
        assert run._kernel.operators["optimize"]["config"]["objective"] == "After the boundary"
        submit(prepared, {"loop": {"max_attempts": 5, "budget": {"token_limit": 1000}}})
        runtime.begin_round("default", 2)
        assert runtime.max_attempts == 5
        assert run._kernel.meter.token_limit == 1000
        assert run._kernel.round_configuration.components == {"optimize": 1}


def test_builtin_persistent_paths_are_isolated_without_changing_old_binding(tmp_path):
    from corsi.kernel.hotfix import state_binding

    original = dict(module="library.common.operators.optimize.continuous_session_mutator",
        name="ContinuousSessionMutator", config=dict(
        session=dict(directory="old-session", scope_id="original", model="model")))
    revised = state_binding(original, tmp_path / "optimize" / "2", 2)
    assert original["config"]["session"]["directory"] == "old-session"
    assert revised["config"]["session"]["directory"] != "old-session"
    assert revised["config"]["session"]["scope_id"] != "original"
    assert state_binding(original, tmp_path, 0) == original
    unrelated = dict(module="tests.support.hotfix_components", name="RememberingOptimize",
                     config=dict(session={"directory": "custom"}, history_directory="custom-history"))
    assert state_binding(unrelated, tmp_path, 2) == unrelated



@pytest.mark.usefixtures("direct_evaluation")
def test_mid_round_switch_resume_reuses_calls_and_extends_limit(prepared):
    crash = False
    with resume_run(prepared) as run:
        kernel = run._kernel

        def interrupt(label):
            nonlocal crash
            if label == "select:completed" and not crash:
                crash = True
                submit(prepared, {"loop": {"max_attempts": 3}, "orchestrator": {
                    "operators": {"optimize": {"config": {"objective": "Hotfixed objective"}}}}})
                raise RuntimeError("round interrupted")

        # The call boundary is after durable stage completion and before call terminal.
        def checkpoint(label):
            if label == "call:completed":
                interrupt("select:completed")

        kernel.checkpoint = checkpoint
        with pytest.raises(RuntimeError, match="round interrupted"):
            run.run()
        assert kernel.journal.get("attempt-0:select") is not None
    with resume_run(prepared) as run:
        result = run.run()
        archive = run._kernel.archive
        assert archive.get("attempt-2:terminal") is not None
        original = run._kernel.journal.get("call:attempt-0:optimize:identity")
        updated = run._kernel.journal.get("call:attempt-1:optimize:identity")
        assert original["implementation"]["config"]["objective"] == "Update the test solver."
        assert updated["implementation"]["config"]["objective"] == "Hotfixed objective"
        assert "component_revision" not in original
        assert updated["component_revision"] == 1
        assert run._kernel.journal.get("attempt-0:select:start:1") is None
        assert result["usage"]["known_tokens"] == 90
        assert run._kernel.snapshots.load(run.root_id)
    with resume_run(prepared) as run:
        assert run.run() == result
    with pytest.raises(ValueError, match="Completed"):
        submit(prepared, {"loop": {"max_attempts": 4}})


def test_worker_change_is_scoped_and_rollback_uses_new_revision(prepared, tmp_path):
    from corsi.contracts.models import OperatorContext
    from corsi.orchestration.runtime import OrchestrationRuntime

    submit(prepared, {"workers": {"optimize": {"client": {
        "config": {"log": str(tmp_path / "new-worker.jsonl")}}}}})
    with resume_run(prepared) as run:
        runtime = OrchestrationRuntime(run._kernel)
        runtime.begin_round("default", 0)
        control = run._kernel.round_configuration
        assert control.components == {"optimize": 1}
        first = control.context("optimize", OperatorContext(call_id="attempt-0")).config["component_state_dir"]
        assert control.worker("diagnose") == run._kernel.model
        submit(prepared, {"workers": {"optimize": {"client": {
            "config": {"log": str(tmp_path / "model.jsonl")}}}}})
        runtime.begin_round("default", 1)
        assert control.components == {"optimize": 2}
        assert first != control.context("optimize", OperatorContext(call_id="attempt-1")).config["component_state_dir"]
        current = control.context("optimize", OperatorContext(call_id="attempt-1")).config["component_state_dir"]
        submit(prepared, {"worker": {"client": {"config": {"log": str(tmp_path / "shared.jsonl")}}}})
        runtime.begin_round("default", 2)
        assert control.components == {"optimize": 2, "diagnose": 3}
        assert control.context("optimize", OperatorContext(call_id="attempt-2")).config["component_state_dir"] == current
        assert control.worker("diagnose")["client"]["config"]["log"].endswith("shared.jsonl")


@pytest.mark.usefixtures("direct_evaluation")
def test_actual_component_memory_continues_unless_that_component_changes(recipe_config, tmp_path):
    recipe_config["worker"] = None
    recipe_config["loop"]["max_attempts"] = 1
    recipe_config["orchestrator"]["operators"]["rollout"] = dict(
        module="library.common.operators.rollout.epoch_batch", name="EpochBatchSampler",
        config=dict(batch_size=1, num_epochs=1, seed=42))
    for stage in ("diagnose", "optimize"):
        recipe_config["orchestrator"]["operators"][stage] = dict(
            module="tests.support.hotfix_components", name="Remembering" + stage.title(),
            config=dict(log=str(tmp_path / f"{stage}.jsonl")))
    recipe = normalize_recipe(recipe_config, base_dir=tmp_path)
    directory = tmp_path / "run"
    with create_run(recipe, run_dir=directory) as run:
        changed = False

        def checkpoint(label):
            nonlocal changed
            if label == "optimize:committed" and not changed:
                changed = True
                submit(directory, {"orchestrator": {"operators": {
                    "optimize": {"module": "tests.support.hotfix_components", "name": "ReplacementOptimize",
                                 "config": {"log": str(tmp_path / "optimize.jsonl"), "label": "replacement"}}}},
                    "loop": {"max_attempts": 3, "stage_timeout": 90, "total_timeout": 1800,
                             "concurrency": {"max_operator_calls": 2, "max_active_workers": 2}, "budget": {"token_limit": 1000}}})

        run._kernel.checkpoint = checkpoint
        result = run.run()
        assert run._kernel.archive.get("attempt-2:terminal") is not None
        assert run._kernel.deadline == run._kernel.journal.get("run")["started_at"] + 1800
        assert run._kernel.meter.token_limit == 1000
        assert run._kernel.config["stage_timeout"] == 90
        assert run._kernel.coordinator.call_limit == 2
        assert run._kernel.coordinator.execution_limit == 2
        from corsi.views.reporting import read_report

        report = read_report(directory)
        assert [row["revisions"] for row in report["hotfix_rounds"]] == [[1], [1]]
        assert report["hotfix_revisions"][0]["revision"] == 1
        run.audit(result["selected_version"])
        assert run.run() == result
    diagnosis = [json.loads(line) for line in (tmp_path / "diagnose.jsonl").read_text().splitlines()]
    optimization = [json.loads(line) for line in (tmp_path / "optimize.jsonl").read_text().splitlines()]
    assert [row["count"] for row in diagnosis] == [1, 2, 3]
    assert [row["count"] for row in optimization] == [1, 1, 2]
    assert [row["implementation"] for row in optimization] == [
        "RememberingOptimize", "ReplacementOptimize", "ReplacementOptimize"]
    assert optimization[0]["directory"] != optimization[1]["directory"]
    assert optimization[1]["directory"] == optimization[2]["directory"]
