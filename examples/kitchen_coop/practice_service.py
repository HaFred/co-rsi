"""Kitchen binding of the shared role-private game practice service."""
from corsi.adapters.targets.games.practice import GamePracticeService
from examples.kitchen_coop.task_adapter import KitchenGame, ROLES, Benchmark

HELDOUT = (101, 211, 307, 1009)


class PracticeService(GamePracticeService):
    roles = ROLES
    game_type = KitchenGame
    max_ticks = 6300
    heldout_seeds = HELDOUT

    def instructions(self):
        training_seed = Benchmark.training_seed(self.ctx.config.get('group_round', 0))
        while training_seed in self.heldout_seeds:
            training_seed += 1000000
        return ("Group practice: the other three seats keep their frozen parent policies and only your own "
                "agents/<role>/policy.js is swapped in, so measure your parent and candidate under identical settings. "
                f"This round's suggested training seed is {training_seed}; use it for exploration and compare parent/candidate on the same seed. "
                "Seed 17 is the fixed public self-validation seed, not an unbiased held-out result. "
                "Use python context/probe.py --seed 17 --seat 0 --max-ticks 6300 "
                "--output <new-private-scratch-directory> for the delivery comparison; keep optimizing until "
                f"self-tested improvement. At most {self.maximum} requests. "
                f"Do not use Validation/Test seeds {self.heldout_seeds}. "
                "The response contains only your own observations, actions and the team standing.")
