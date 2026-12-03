"""Shared local-game execution and agent-facing protocol."""

from .game import Game, GameTarget
from .benchmark import GameBenchmark

__all__ = ['Game', 'GameTarget', 'GameBenchmark']
