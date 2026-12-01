# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Validate native resources within the ordinary YAML-compiled Scope."""

from corsi.contracts.models import Decision
from library.operators.filter.declared_change_paths import DeclaredChangePathsFilter
from library.operators.filter.resource_guard import ResourceGuard


class JiuwenResourceGuard(ResourceGuard):
    default_backend = "jiuwenswarm"

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        value = dict(config)
        ahe = value.pop("ahe", False)
        if not isinstance(ahe, bool):
            raise ValueError("ahe must be boolean")
        return dict(super().normalize_config(value, base_dir=base_dir), ahe=ahe)

    def __init__(self, *, ahe=False, **config):
        super().__init__(**config)
        self.ahe = ahe

    def check(self, parent, candidate, diff, rollout, ctx):
        result = super().check(parent, candidate, diff, rollout, ctx)
        if not result.accepted:
            return result
        if self.ahe:
            return DeclaredChangePathsFilter().check(parent, candidate, diff, rollout, ctx)
        return Decision(True, "Native resource configuration and changed syntax valid")
