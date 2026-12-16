# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Unified user-facing configuration detection, strategy inference, and loading."""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from corsi.run.experiment import _config_path
from corsi.run.native_methods import FLOW_STRATEGIES
from corsi.substrate.yaml_config import load_configuration

ConfigKind = Literal["agent", "workspace"]
RunMode = Literal["baseline", "evolution"]

_COMPONENT_RCA_DIAGNOSE = frozenset(
    {
        ("library.common.operators.diagnose.component_rca", "ComponentDiagnose"),
        ("library.domains.swebench.operators.diagnose.trace_comparison", "TraceComparisonDiagnose"),
        ("library.domains.swebench.operators.diagnose.paired_component_rca", "PairedComponentRCA"),
    }
)
_COMPONENT_RCA_OPTIMIZE = frozenset(
    {
        ("library.common.operators.optimize.component_rca", "ComponentOptimize"),
    }
)


class ConfigLoadError(ValueError):
    """Raised when configuration type detection or routing fails."""


@dataclass(frozen=True)
class LoadedConfig:
    """Normalized configuration returned by the unified loader."""

    kind: ConfigKind
    path: Path
    config: dict[str, Any]
    warnings: list[dict[str, str]]
    resolved: Any


def run_mode(config: Mapping[str, Any]) -> RunMode:
    """Derive execution mode directly from the canonical configuration."""
    loop = config.get("loop")
    orchestrator = config.get("orchestrator")
    zero_attempts = isinstance(loop, Mapping) and loop.get("max_attempts") == 0
    is_eval_flow = orchestrator is None or (
        isinstance(orchestrator, Mapping) and orchestrator.get("use") == "evaluation"
    )
    if zero_attempts or is_eval_flow:
        return "baseline"
    return "evolution"


def infer_strategy(orchestrator: Mapping[str, Any] | None) -> str | None:
    """Infer the effective Agent evolution strategy from the orchestrator block."""
    if not isinstance(orchestrator, Mapping):
        return None
    use = orchestrator.get("use", "default")
    if use == "evaluation":
        return None
    if use in FLOW_STRATEGIES:
        return FLOW_STRATEGIES[use]
    if use != "default":
        return None
    operators = orchestrator.get("operators")
    if not isinstance(operators, Mapping):
        return "bounded_patch"
    diagnose = operators.get("diagnose") or {}
    optimize = operators.get("optimize") or {}
    from corsi.run.native_methods import is_liteagent_editor

    if isinstance(optimize, Mapping) and is_liteagent_editor(optimize):
        return "ahe"
    if (diagnose.get("module"), diagnose.get("name")) in _COMPONENT_RCA_DIAGNOSE or (
        optimize.get("module"),
        optimize.get("name"),
    ) in _COMPONENT_RCA_OPTIMIZE:
        return "component_rca"
    return "bounded_patch"


def detect_config_kind(mapping: Any) -> ConfigKind:
    """Detect whether a parsed configuration targets an Agent or Workspace."""
    if not isinstance(mapping, Mapping):
        raise ConfigLoadError("Configuration must be a mapping")
    if "extends" in mapping:
        raise ConfigLoadError(
            "Legacy 'extends' inheritance is no longer supported; use a single YAML with target.kind"
        )
    target = mapping.get("target")
    if isinstance(target, Mapping) and "kind" in target:
        kind = target["kind"]
        if kind in ("agent", "workspace"):
            return kind
        raise ConfigLoadError(f"target.kind: expected 'agent' or 'workspace', got {kind!r}")
    if "agent" in mapping:
        raise ConfigLoadError("Top-level 'agent' is no longer supported; use target.kind: 'agent'")
    raise ConfigLoadError("Configuration must declare target.kind: 'agent' or 'workspace'")


def detect_config_kind_from_path(
    path: str | Path,
    *,
    content: bytes | str | None = None,
) -> ConfigKind:
    """Read a YAML configuration (or builtin: reference) and detect its target kind."""
    resolved = _config_path(path)
    if content is None:
        raw = resolved.resolve(strict=True).read_bytes()
    else:
        raw = content.encode("utf-8") if isinstance(content, str) else content
    data = load_configuration(raw)
    return detect_config_kind(data)


def load_config(
    path: str | Path,
    *,
    content: bytes | str | None = None,
    components: bool = False,
    validation_timeout: float = 20,
    registry=None,
    cancelled=lambda: False,
) -> LoadedConfig:
    """Load and normalize any user-authored configuration through the unified entrypoint."""
    resolved_path = _config_path(path)
    if content is None:
        raw: bytes = resolved_path.resolve(strict=True).read_bytes()
    else:
        raw = content.encode("utf-8") if isinstance(content, str) else content
    kind = detect_config_kind(load_configuration(raw))
    if kind == "agent":
        from corsi.run.experiment import load_experiment

        resolved = load_experiment(resolved_path, content=raw)
        return LoadedConfig(
            kind="agent",
            path=resolved_path,
            config=resolved["config"],
            warnings=list(resolved.get("warnings", ())),
            resolved=resolved,
        )
    from corsi.kernel.recipe import load_recipe

    resolved = load_recipe(
        resolved_path,
        content=raw,
        validation_timeout=validation_timeout,
        registry=registry,
        components=components,
        cancelled=cancelled,
    )
    return LoadedConfig(
        kind="workspace",
        path=resolved_path,
        config=resolved.config,
        warnings=list(resolved.warnings),
        resolved=resolved,
    )
