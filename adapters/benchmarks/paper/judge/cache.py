# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Compatibility import for the shared judge cache; one implementation."""

import sys

from adapters.benchmarks.common.judge import cache as _implementation

sys.modules[__name__] = _implementation
