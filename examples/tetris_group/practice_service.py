"""Tetris binding of the shared role-private game practice service."""
from corsi.adapters.targets.games.practice import GamePracticeService
from examples.artifact_optimization.tetris_task import TetrisGame, LANES


class PracticeService(GamePracticeService):
    roles = tuple(LANES)
    policy_name = 'policy.mjs'
    game_type = TetrisGame
    max_ticks = 18000
    min_seed = 1
