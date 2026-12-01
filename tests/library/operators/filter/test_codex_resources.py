# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Behavior evidence for registered Codex resources, subprocess and Responses wire."""

from corsi.run.experiment import plan_experiment
from tests.support.paths import PROJECT


def test_codex_filter_only_requires_visible_resources(tmp_path):
    plan = plan_experiment(
        PROJECT / "tests/fixtures/evolution/codex-searchqa.yaml",
        tmp_path / "input",
    )
    binding = plan["recipe"]["orchestrator"]["operators"]["filter"]
    required = binding["config"]["required_entries"]
    assert "python_core/__init__.py" not in required
    assert "python_core/loop.py" not in required  # Full validation belongs to candidate_check.
    assert required["AGENTS.md"] is True
    assert required["config.toml"] is True
    assert binding["name"] == "CodexGuard"


def test_scoped_filter_uses_only_selected_harness(monkeypatch):
    from types import SimpleNamespace

    from corsi.agents.liteagent import scoped_resources
    from library.operators.filter.resource_guard import ResourceGuard

    def reject(*args, **kwargs):
        raise ValueError("LiteAgent-only rule")

    with monkeypatch.context() as patch:
        patch.setattr(scoped_resources, "validate_scoped_resources", reject)
        candidate = SimpleNamespace(files={"AGENTS.md": b"instructions"})
        assert ResourceGuard(backend="codex").check(candidate, candidate, [], None, None).accepted
        verdict = ResourceGuard(backend="liteagent").check(candidate, candidate, [], None, None)
        assert not verdict.accepted and verdict.reason == "LiteAgent-only rule"

    source = SimpleNamespace(files={"codex-rs/core/src/session/mod.rs": b"mod runner;"})
    assert ResourceGuard(backend="codex-source").check(source, source, [], None, None).accepted
    assert not ResourceGuard(backend="codex").check(source, source, [], None, None).accepted

    partial = SimpleNamespace(files={"agent.yaml": b"tools: [hidden_tool]"})
    assert ResourceGuard(backend="liteagent").check(partial, partial, [], None, None).accepted


def test_direct_recipe_binds_generic_resource_filter_to_target(tmp_path):
    from corsi.kernel.assembly import _behavior
    from corsi.kernel.recipe import normalize_recipe
    from corsi.kernel.runtime import implementation
    from corsi.run.harness import bind_target_scoped_filter

    plan = plan_experiment(
        PROJECT / "tests/fixtures/evolution/codex-searchqa.yaml", tmp_path / "input",
    )
    recipe = plan["recipe"]
    recipe["orchestrator"]["operators"]["filter"] = dict(
        module="corsi.adapters.operators.resource_guard", name="ResourceGuard",
        config={"backend": "liteagent"},
    )
    normalized = normalize_recipe(recipe, base_dir=tmp_path, components=False).config
    assert normalized["orchestrator"]["operators"]["filter"]["config"]["backend"] == "codex"
    recipe["orchestrator"]["operators"]["filter"]["config"].pop("backend")
    archived = _behavior(recipe)
    assert archived["orchestrator"]["operators"]["filter"]["config"]["backend"] == "codex"
    assert recipe["orchestrator"]["operators"]["filter"]["config"] == {}

    # Kernel captures each implementation with a shallow copy before dispatch.
    # Binding an older run's Filter must leave its recorded config intact.
    dispatch = dict(module="library.operators"
    ".filter.resource_guard", name="ResourceGuard", config={})
    frozen = implementation(dispatch, "check")
    bind_target_scoped_filter(recipe["target"], {"filter": dispatch})
    assert frozen["config"] == {}
    assert dispatch["config"]["backend"] == "codex"
