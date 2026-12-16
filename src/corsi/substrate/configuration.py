# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Small shared checks for component-owned configuration."""

import copy
import math


class ConfigurationError(ValueError):
    def __init__(self, path, reason):
        self.path, self.reason = path, reason
        super().__init__(f"{path}: {reason}")


def config_warning(path: str, reason: str) -> dict[str, str]:
    """Create a structured non-blocking configuration warning."""
    return {"level": "warn", "path": path, "reason": reason}


def format_warning(item, *, include_level: bool = True) -> str:
    """Format a structured configuration warning for user-facing stderr and reports."""
    prefix = f"{item['path']}: " if item.get("path") else ""
    body = f"{prefix}{item['reason']}"
    return f"[WARN] {body}" if include_level else body


def dedupe_warnings(items) -> list[dict[str, str]]:
    """Deduplicate structured warnings while preserving order."""
    seen: set[tuple[str, str, str]] = set()
    result: list[dict[str, str]] = []
    for item in items or ():
        if not isinstance(item, dict):
            continue
        entry = {
            "level": str(item.get("level") or "warn"),
            "path": str(item.get("path") or ""),
            "reason": str(item.get("reason") or ""),
        }
        key = (entry["level"], entry["path"], entry["reason"])
        if entry["reason"] and key not in seen:
            seen.add(key)
            result.append(entry)
    return result


def fields(value, defaults, required=()):
    if not isinstance(value, dict) or any(not isinstance(k, str) for k in value):
        raise ConfigurationError("", "Expected a string-keyed mapping")
    unknown = set(value) - set(defaults) - set(required)
    if unknown:
        raise ConfigurationError(sorted(unknown)[0], "Unknown field")
    missing = set(required) - set(value)
    if missing:
        raise ConfigurationError(sorted(missing)[0], "Required field")
    result = copy.deepcopy(defaults)
    result.update(copy.deepcopy(value))
    return result


def integer(value, path, minimum=None):
    if type(value) is not int or (minimum is not None and value < minimum):
        raise ConfigurationError(path, "Invalid integer or range")
    return value


def number(value, path, minimum=0, *, inclusive=False):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ConfigurationError(path, "Expected a finite number")
    if value < minimum or (not inclusive and value == minimum):
        raise ConfigurationError(path, "Number outside allowed range")
    return value


def text(value, path):
    if not isinstance(value, str) or not value.strip():
        raise ConfigurationError(path, "Expected nonempty text")
    return value


def json_copy(value, path=""):
    """Reject Python-only values rather than silently changing their meaning."""
    if isinstance(value, dict):
        if any(not isinstance(k, str) for k in value):
            raise ConfigurationError("", "JSON keys must be strings")
        return {k: json_copy(v, f"{path}.{k}".strip(".")) for k, v in value.items()}
    if isinstance(value, list):
        return [json_copy(v, f"{path}.{i}".strip(".")) for i, v in enumerate(value)]
    if value is None or type(value) in (str, int, bool):
        return value
    if isinstance(value, float) and math.isfinite(value):
        return value
    raise ConfigurationError(path, "Expected finite JSON data")


def stage_overrides(value, default):
    """Validate overrides and canonicalize inherited timeouts."""
    number(default, "stage_timeout")
    stages = {"select", "rollout", "diagnose", "optimize", "filter", "gate"}
    if not isinstance(value, dict):
        raise ConfigurationError("stage_overrides", "Expected a mapping")
    result = {}
    for stage, override in value.items():
        path = f"stage_overrides.{stage}"
        if stage not in stages:
            raise ConfigurationError(path, "Unknown stage")
        try:
            entry = fields(override, {}, required=("timeout",))
            number(entry["timeout"], "timeout")
        except ConfigurationError as exc:
            raise ConfigurationError(f"{path}.{exc.path}".rstrip("."), exc.reason) from exc
        if entry["timeout"] != default:
            result[stage] = entry
    return result


def active_reference(config, path):
    """Zero-attempt runs never dispatch Worker or experience model work."""
    return not (
        config.get("loop", {}).get("max_attempts") == 0
        and any(path == prefix or path.startswith(prefix + ".") for prefix in ("worker", "experience"))
    )


def _check_str_keys(node):
    if isinstance(node, dict):
        if any(not isinstance(k, str) for k in node):
            raise ConfigurationError("scheduling", "Expected a string-keyed mapping")
        for item in node.values():
            _check_str_keys(item)


def scheduling_options(value):
    """Validate and resolve 3-tier progressive scheduling configuration."""
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ConfigurationError("scheduling", "Expected a string-keyed mapping")
    _check_str_keys(value)
    from corsi.substrate.scheduling.config_mapping import PROFILES, resolve_scheduling_config

    allowed = {
        "parallelism",
        "profile",
        "devices",
        "quotas",
        "max_staleness",
        "clock_budget",
    }
    unknown = set(value) - allowed
    if unknown:
        raise ConfigurationError("scheduling." + sorted(unknown)[0], "Unknown field")
    if "profile" in value and value["profile"] not in PROFILES:
        raise ConfigurationError("scheduling.profile", f"Expected one of {sorted(PROFILES)}")
    try:
        resolve_scheduling_config(value)
    except (ValueError, TypeError, AttributeError) as exc:
        raise ConfigurationError("scheduling", str(exc)) from exc
    return copy.deepcopy(value)
