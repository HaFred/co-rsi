# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Validate Codex configuration and syntax without running candidate code."""

from library.operators.filter.resource_guard import ResourceGuard


class CodexGuard(ResourceGuard):
    default_backend = "codex"
