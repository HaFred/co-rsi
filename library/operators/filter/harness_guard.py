# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Combine Harness resource and AHE manifest checks."""

from corsi.contracts.models import ScopeSpec
from corsi.substrate.storage.scope_guard import ScopeGuard
from library.operators.filter.declared_change_paths import DeclaredChangePathsFilter
from library.operators.filter.resource_guard import ResourceGuard


class HarnessGuard(ResourceGuard):

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        value = dict(config)
        editable = value.pop("editable_globs", [])
        ScopeGuard(ScopeSpec(editable))
        return dict(
            super().normalize_config(value, base_dir=base_dir), editable_globs=list(editable)
        )

    def __init__(self, editable_globs=(), **config):
        super().__init__(**config)
        self.editable = ScopeGuard(ScopeSpec(editable_globs))

    def check(self, parent, candidate, diff, rollout, ctx):
        result = super().check(parent, candidate, diff, rollout, ctx)
        if not result.accepted:
            return result
        return DeclaredChangePathsFilter().check(parent, candidate, diff, rollout, ctx)

    def editable_path(self, path):
        return self.editable.resolve(path)
