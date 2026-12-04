# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Compatibility import for task-owned legal-view players."""
from adapters.benchmarks.games.werewolf.context.game import players

from .harness import baseline


class Player(players.Player):
    def __init__(self, lane, product=None, **options):
        super().__init__(lane, product or baseline(lane), **options)


def __getattr__(name):
    return getattr(players, name)
