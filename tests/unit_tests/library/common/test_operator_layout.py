# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Root-level modules are reserved for shared package infrastructure."""

import importlib
import inspect

import yaml

from tests.support.paths import PROJECT


def test_operator_helpers_are_organized_by_consumers():
    assert {path.name for path in (PROJECT / "library/common/operators").glob("*.py")} == {
        "__init__.py",
        "_artifact_task.py",
        "_task_function.py",
    }


def test_algorithm_operators_are_registered_under_their_stage():
    from corsi.kernel.registry import builtin_registry

    for entry in builtin_registry().list():
        if not entry.module.startswith("library.algorithms."):
            continue
        parts = entry.module.split(".")
        assert parts[3:5] == ["operators", entry.stage], entry
        algorithm = PROJECT / "library/algorithms" / parts[2]
        assert not (algorithm / "operators.py").exists(), entry
        assert PROJECT.joinpath(*parts).with_suffix(".py").is_file(), entry


def test_no_algorithm_has_top_level_operators_module():
    algorithms = PROJECT / "library/algorithms"
    for algorithm in sorted(algorithms.iterdir()):
        if algorithm.is_dir() and not algorithm.name.startswith("_"):
            assert not (algorithm / "operators.py").exists(), algorithm


def test_all_builtin_operators_resolve_to_stage_subclasses():
    from corsi.contracts import interfaces
    from corsi.kernel.registry import builtin_registry

    stage_bases = {
        "select": interfaces.SelectOperator,
        "rollout": interfaces.RolloutOperator,
        "diagnose": interfaces.DiagnoseOperator,
        "optimize": interfaces.OptimizeOperator,
        "filter": interfaces.FilterOperator,
        "gate": interfaces.GateOperator,
        "experience": interfaces.ExperienceOperator,
    }
    for entry in builtin_registry().list():
        mod = importlib.import_module(entry.module)
        cls = mod
        for attr in entry.implementation.split("."):
            cls = getattr(cls, attr)
        assert isinstance(cls, type) and issubclass(cls, stage_bases[entry.stage]), entry


def test_all_builtin_orchestrators_are_importable():
    from library.common.orchestrators import BUILTINS

    for name, modname in BUILTINS.items():
        mod = importlib.import_module(modname)
        assert hasattr(mod, "Orchestrator") or hasattr(mod, "run"), f"{name}: {modname}"


def test_all_validate_loop_hooks_match_contract():
    for path in sorted((PROJECT / "library").rglob("*.py")):
        if "def validate_loop(" not in path.read_text(encoding="utf-8"):
            continue
        modname = path.relative_to(PROJECT).with_suffix("").as_posix().replace("/", ".")
        mod = importlib.import_module(modname)
        params = list(inspect.signature(mod.validate_loop).parameters)
        assert params == ["config", "loop"], f"{modname}: {params}"


def test_all_registered_harness_manifests_are_valid_yaml():
    from corsi.agents.registry import HARNESSES

    for name, spec in HARNESSES.items():
        manifest = getattr(spec, "resource_manifest", None)
        if not manifest:
            continue
        path = PROJECT / "src/corsi/agents" / manifest
        assert path.is_file(), f"{name}: missing manifest {path}"
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
        assert isinstance(doc, dict), f"{name}: invalid YAML mapping in {path}"


def test_every_algorithm_has_one_recipe_and_its_own_orchestrator():
    from corsi.orchestration.assembly import load
    from corsi.run.native_methods import method_recipe

    algorithms = PROJECT / "library/algorithms"
    assert {path.name for path in algorithms.iterdir() if (path / "recipe.yaml").exists()} == {
        "gepa",
        "ace",
        "ahe",
        "arbor",
        "rrsi",
        "opro",
        "skillopt",
        "evo_harness",
            "dgm",
            "hyperagents",
            "meta_harness",
            "hgm",
        }
    for method in (
        "gepa",
        "ace",
        "ahe",
        "arbor",
        "rrsi",
        "opro",
        "skillopt",
        "evo_harness",
        "dgm",
        "hyperagents",
    ):
        use = "population" if method == "gepa" else method
        assert load(use).__name__ == f"library.algorithms.{method}.orchestrator"
        if method != "rrsi":
            assert method_recipe(method)["orchestrator"]["use"] == use
    assert load("hgm").__name__ == "library.algorithms.hgm.orchestrator"
