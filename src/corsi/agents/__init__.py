# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Built-in execution backends; independent of the evolution kernel."""

DEFAULT_AGENT = "liteagent"

__all__ = ["LiteAgent", "DEFAULT_AGENT"]


def __getattr__(name):
    if name == "LiteAgent":
        from corsi.agents.liteagent import LiteAgent

        return LiteAgent
    raise AttributeError(f"{__name__!r} has no attribute {name!r}")
