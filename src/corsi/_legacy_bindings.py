# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Interpret historical component bindings outside Benchmark selection."""

_LAYOUT_MODULES = {
    "library.ace.playbook": "library.algorithms.ace.operators._shared.ace.playbook",
    "library.operators._ace_playbook_format": (
        "library.algorithms.ace.operators._shared.ace.playbook"
    ),
    "corsi.adapters.targets.agent_target": "corsi.adapters.targets.harness.agent",
    "corsi.adapters.targets.broker_target": "corsi.adapters.shared.broker_task",
    "corsi.adapters.targets.harness.broker": "corsi.adapters.shared.broker_task",
    "corsi.adapters.targets.snapshot_harness": "corsi.adapters.targets.harness.legacy",
    "corsi.adapters.targets.cannforge_agent": "corsi.adapters.targets.cannbench.cannforge",
    "corsi.adapters.targets.cannbench_product": "corsi.adapters.targets.cannbench.product",
    "library.specialized.paper_artifact.target": "corsi.adapters.targets.paper",
    "library.specialized.paper_artifact.diagnoser": "library.domains.paper.paper_diagnose",
    "library.specialized.paper_artifact.mutator": "library.domains.paper.paper_optimize",
    "library.specialized.paper_artifact.guardrail": "library.domains.paper.paper_filter",
    "library.specialized.paper_artifact.gate": "library.domains.paper.paper_gate",
}


def normalize_legacy_jiuwen_bindings(experiment):
    """Translate empty rollout placeholders in old JiuwenSwarm QA Experiments."""
    agent = experiment.get("agent", {})
    benchmark = experiment.get("benchmark", {})
    flow = experiment.get("orchestrator")
    if (
        agent.get("backend") != "jiuwenswarm"
        or benchmark.get("name") not in ("searchqa", "hotpotqa")
        or experiment.get("training") is not None
    ):
        return
    if not isinstance(flow, dict) or not isinstance(flow.get("operators"), dict):
        return
    operators = flow["operators"]
    rollout = operators.get("rollout")
    if not isinstance(rollout, dict):
        return
    legacy_rollout = dict(
        module="library.common.operators.rollout.epoch_batch", name="EpochBatchSampler"
    )
    from corsi.compatibility import reference

    if reference(rollout) not in (legacy_rollout, dict(legacy_rollout, config={})):
        return
    samplers = {
        ("ahe", "ahe"): "full_or_random_sampler",
        ("gepa", "population"): "gepa_minibatch_sampler",
        ("ace", "ace"): "ace_task_stream_sampler",
    }
    strategy = (experiment.get("evolution") or {}).get("strategy")
    sampler = samplers.get((strategy, flow.get("use")))
    if sampler is None:
        return
    operators["rollout"] = {"use": sampler}
    if strategy != "ahe":
        return
    gate = operators.get("gate")
    legacy_gate = dict(
        module="library.algorithms.ahe.operators.gate.ahe_attribution_gate",
        name="AHEAttributionGate",
    )
    fixed_gate = {"use": "ahe_attribution_gate"}
    if reference(gate) in (
        legacy_gate,
        dict(legacy_gate, config={}),
        fixed_gate,
        dict(fixed_gate, config={}),
    ):
        del operators["gate"]
