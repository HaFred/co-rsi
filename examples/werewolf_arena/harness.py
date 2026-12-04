# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Compatibility import for task-owned harness execution."""
from pathlib import Path

from adapters.benchmarks.games.werewolf.context.game.harness import (
    digest,
    dumps,
    load,
    parse_answer,
    publish,
    runtime_fingerprint,
    transform,
    validate,
)


def baseline(lane):
    return load(Path(__file__).parent / 'task/agents' / lane['id'])


__all__ = [
    "baseline",
    "digest",
    "dumps",
    "load",
    "parse_answer",
    "publish",
    "runtime_fingerprint",
    "transform",
    "validate",
]
