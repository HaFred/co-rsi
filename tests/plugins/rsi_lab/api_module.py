# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Load the RSI Lab plugin under a test-specific module name."""

import importlib.util

from tests.support.paths import PROJECT

PLUGIN = PROJECT / "plugins/rsi-lab"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
