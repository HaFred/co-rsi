# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""GEPA population budget, screening and terminal version selection."""

from types import SimpleNamespace
from unittest.mock import Mock
import pytest
from corsi.contracts.models import OperatorContext, VersionSummary
from library.algorithms.gepa.config import normalize_population
from library.algorithms.gepa.orchestrator import PopulationOrchestrator


from tests.library.orchestration_script import scripted_runtime

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    "direction,scores,selected",
    [
        ("maximize", [0.5, 0.8], "child"),
        ("minimize", [0.5, 0.8], "root"),
        ("maximize", [0.5, 0.5], "root"),
    ],
)
def test_population_terminal_selection(direction, scores, selected):
    rt = scripted_runtime()
    rt.tasks = [SimpleNamespace(split="train"), SimpleNamespace(split="val")]
    rt.config = {"evaluation_options": {}, "primary_metric": "score"}
    rt.metric_calls.return_value = 4
    rt.terminal.return_value = dict(status="admitted", candidate={"snapshot_id": "child"})
    rt.validation_report.return_value = {
        "conditions": {"metrics": {"score": {"direction": direction}}}
    }

    def versions(ids):
        return tuple(
            VersionSummary(v, val_score=scores[i]) for i, v in enumerate(ids)
        )

    rt.versions.side_effect = versions
    rt.load_record.return_value = {"population": [], "metric_calls": 4}
    config = normalize_population({"num_epochs": 1, "reflection_minibatch_size": 1})
    # One full epoch has two batches under the published budget formula.
    rt.stop_reason.side_effect = ["budget_exhausted"]
    rt.terminal.side_effect = [rt.terminal.return_value, None]
    PopulationOrchestrator().run(SimpleNamespace(runtime=rt, root="root", config=config))
    rt.promote.assert_called_once_with(selected, key="population:promotion")
    assert rt.finish_selected.call_args.args == ("budget_exhausted", [selected], selected)
    rt.call.assert_not_called()


@pytest.mark.parametrize(
    "calls,attempts,reason",
    [([4, 4], 0, "metric_budget"), ([3, 5, 5], 1, "metric_budget"), ([0, 1, 2], 2, "epoch_limit")],
)
def test_population_budget_admission(calls, attempts, reason):
    rt = scripted_runtime()
    rt.tasks = [SimpleNamespace(split="train"), SimpleNamespace(split="val")]
    rt.config = {"evaluation_options": {}, "primary_metric": "score"}
    rt.metric_calls.side_effect = calls
    rt.terminal.return_value = None
    rt.validation_report.return_value = {
        "conditions": {"metrics": {"score": {"direction": "maximize"}}}
    }
    rt.load_record.return_value = {"population": [], "metric_calls": calls[-1]}
    config = normalize_population(
        {"max_metric_calls": 4, "num_epochs": 1, "reflection_minibatch_size": 1}
    )
    policy = PopulationOrchestrator()
    policy.attempt = Mock()
    rt.terminal.side_effect = [None, dict(status="no_change"), None, dict(status="no_change")]
    policy.run(SimpleNamespace(runtime=rt, root="root", config=config))
    assert policy.attempt.call_count == attempts
    assert rt.finish_selected.call_args.args[0] == reason


@pytest.mark.parametrize(
    "perfect,guard,gate",
    [
        (True, True, True),
        (False, False, True),
        (False, True, False),
        (False, True, True),
    ],
)
def test_population_attempt_decisions(perfect, guard, gate):
    rt = scripted_runtime(guard=guard, gate=gate)
    rt.tasks = [SimpleNamespace(split="train", task_id="t", public_input={})]
    rt.config = {
        "primary_metric": "score",
        "operators": {"optimize": {"config": {"optimization_object": {"paths": ["prompt"]}}}},
    }
    report = {
        "items": [{"task_id": "t", "status": "graded", "scores": {"score": 1 if perfect else 0}}],
        "conditions": {"tasks": [("t", "id")]},
    }
    responses = {
        "select": SimpleNamespace(parent_id="root"),
        "rollout": report,
        "diagnose": object(),
        "optimize": {"snapshot_id": "child"},
        "filter": SimpleNamespace(accepted=guard, reason="guard"),
        "gate": SimpleNamespace(accepted=gate, reason="gate"),
    }

    def call_response(op, **kwargs):
        response = responses.get(op)
        assert response is not None, f"Unexpected operator call: {op}"
        return response

    rt.call.side_effect = call_response
    config = normalize_population({})
    PopulationOrchestrator().attempt(rt, "attempt-0", ["root"], (), 0, config)
    calls = [c.args[0] for c in rt.call.call_args_list]
    if perfect:
        assert calls == ["select", "rollout"]
        assert rt.finish_attempt.call_args.args[2] == "perfect_minibatch"
    elif not guard:
        assert calls[-1] == "filter"
        rt.evaluate.assert_not_called()
    else:
        assert calls == ["select", "rollout", "diagnose", "optimize", "filter", "gate"]
        assert rt.conclude_gate.call_args.kwargs == {"accept": gate, "admission": True}
    rt.evaluate.assert_not_called()
    if perfect or not guard:
        rt.conclude_gate.assert_not_called()


def test_population_passes_reference_versions_to_filter_and_honors_duplicate_result():
    rt = scripted_runtime(guard=False)
    rt.tasks = [SimpleNamespace(split="train", task_id="t", public_input={})]
    rt.config = {"primary_metric": "score"}

    def call(operator, **kwargs):
        values = {
            "select": SimpleNamespace(parent_id="root"),
            "rollout": {"items": []},
            "diagnose": object(),
            "optimize": {"snapshot_id": "child"},
            "filter": SimpleNamespace(accepted=False, reason="duplicate_instruction"),
        }
        result = values.get(operator)
        assert result is not None, f"Unexpected operator call: {operator}"
        return result

    rt.call.side_effect = call
    PopulationOrchestrator().attempt(
        rt,
        "attempt-0",
        ["root", "specialist"],
        (),
        0,
        normalize_population({"skip_perfect_score": False}),
    )
    assert [c.args[0] for c in rt.call.call_args_list] == [
        "select",
        "rollout",
        "diagnose",
        "optimize",
        "filter",
    ]
    assert rt.call.call_args.kwargs["stage_input"]["comparison_versions"] == ("root", "specialist")
    assert rt.finish_attempt.call_args.args[1:] == ("rejected_filter", "duplicate_instruction")
    rt.gate_reports.assert_not_called()
    rt.evaluate.assert_not_called()
