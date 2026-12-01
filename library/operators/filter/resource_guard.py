# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Validate resource configuration without importing candidate code."""

import yaml

from corsi.agents.registry import harness, validate_scoped_resources
from corsi.contracts.models import Decision
from library.operators.filter.syntax_check import SyntaxCheck


class ResourceGuard(SyntaxCheck):
    default_backend = "liteagent"

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        options = dict(config)
        backend = options.pop("backend", cls.default_backend)
        harness(backend)
        normalized = super().normalize_config(options, base_dir=base_dir)
        if "backend" in config:
            normalized["backend"] = backend
        return normalized

    def __init__(self, *, backend=None, **config):
        super().__init__(**config)
        self.backend = self.default_backend if backend is None else backend

    def check(self, parent, candidate, diff, rollout, ctx):
        verdict = super().check(parent, candidate, diff, rollout, ctx)
        if not verdict.accepted:
            return verdict
        try:
            validate_scoped_resources(
                self.backend, candidate.files, {row.path for row in diff},
                parent=parent.files, editable=self.editable_path,
            )
        except (KeyError, ValueError, TypeError, yaml.YAMLError) as error:
            return Decision(False, str(error))
        return Decision(True, "Resource configuration and changed Python syntax valid")

    editable_path = None
