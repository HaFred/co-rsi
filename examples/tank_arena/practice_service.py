"""Tank binding of the shared role-private game practice service."""
from corsi.adapters.targets.games.practice import GamePracticeService
from examples.tank_arena.task_adapter import TankGame, ROLES


class PracticeService(GamePracticeService):
    roles = ROLES
    game_type = TankGame
