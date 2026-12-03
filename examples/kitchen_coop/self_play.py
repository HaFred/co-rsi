"""Kitchen task binding: one editable policy controls all four independent seats."""
import dataclasses
import json
from pathlib import Path
import shutil

from corsi.adapters.targets.games import GameTarget
from corsi.adapters.targets.games.practice import GamePracticeService
from examples.kitchen_coop.task_adapter import KitchenGame, Benchmark as TeamBenchmark, ROLES

POLICY = 'agents/team/policy.js'
HELDOUT = (101, 211, 307, 1009)


class SelfPlayGame(KitchenGame):
    def run(self, workspace, evidence, public_input, rules, *, timeout=None, policy_override=None):
        if policy_override:
            values = set(policy_override.values())
            if len(values) != 1 or set(policy_override) - set(ROLES):
                raise ValueError('Self-play requires one identical policy for every seat')
            source = next(iter(values))
            policy_override = {role: source for role in ROLES}
        return super().run(workspace, evidence, public_input, rules, timeout=timeout,
                           policy_override=policy_override)

    def finish(self, result, request, evidence):
        result = super().finish(result, request, evidence)
        if len({p['source_sha256'] for p in result['roster']}) != 1:
            raise ValueError('Self-play lineup contains different policies')
        return result


class Target(GameTarget):
    game_type = SelfPlayGame
    execution_timeout = 600

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return TeamBenchmark.normalize_config(config, base_dir=base_dir)


class Benchmark(TeamBenchmark):
    test_players = ()  # Four identical policies already cover every seat in the same game.
    grader_id = 'local-kitchen-v2-selfplay-zero-fault-score'
    runtime_id = 'local-kitchen-v2-selfplay-four-identical-policies'

    @classmethod
    def prepare(cls, config, context):
        value = super().prepare(config, context)
        for task in value['tasks']:
            task['task_id'] = task['task_id'].replace('kitchen-', 'kitchen-selfplay-', 1)
            task['content_id'] = f"{cls.runtime_id}-{task['split']}-{task['public_input']['seed']}"
        return value

    def grade(self, task, output, *, timeout):
        scores = super().grade(task, output, timeout=timeout)
        # A crashed chef cannot buy a promotion with a partial team score.
        if scores['team.faults']:
            scores = {key: (value if key.endswith('.faults') else 0.) for key,value in scores.items()}
        return scores


class PracticeService(GamePracticeService):
    roles = ROLES
    policy_path = POLICY
    game_type = SelfPlayGame
    max_ticks = 6300
    heldout_seeds = HELDOUT

    def __init__(self, workspace, state, candidate, ctx, config, **limits):
        ctx = dataclasses.replace(ctx, config=dict(ctx.config, agent_id=ROLES[0]))
        super().__init__(workspace, state, candidate, ctx, config, **limits)

    def instructions(self):
        return ("Self-play practice: every seat runs your submitted agents/team/policy.js, "
                "with independent JS memory and its own seat observation. There are no frozen baseline teammates. "
                "Use python context/probe.py --seed 17 --seat 0 --max-ticks 6300 --output <new-private-scratch-directory>. "
                "Compare parent and candidate under identical settings; continue optimizing until self-tested improvement. "
                f"At most {self.maximum} requests. Forbidden held-out seeds: {self.heldout_seeds}. "
                "The response includes team score and the requested seat's actual observations/actions.")


def materialize_task(destination):
    """Freeze the shared engine and one seed without copying evolving team policies."""
    destination = Path(destination)
    original = Path(__file__).with_name('task')
    shutil.copytree(original/'context', destination/'context',
                    ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
    policy = destination/POLICY
    policy.parent.mkdir(parents=True)
    shutil.copyfile(original/'agents/player_1/policy.js', policy)
    (policy.parent/'metadata.json').write_text(json.dumps(dict(display_name='初始共享策略')),encoding='utf-8')
    objective = Path(__file__).with_name('SELF_PLAY_OBJECTIVE.md').read_text(encoding='utf-8')
    (destination/'context/OBJECTIVE.md').write_text(objective,encoding='utf-8')
    (destination/'context/KNOWLEDGE.md').write_text(
        'One optimizer edits agents/team/policy.js. Every formal and practice match loads this '
        'same source into four independent chef instances, each with its own seat, observation '
        'and JS memory. There are no baseline teammates. Read context/ACTION_GUIDE.md first for actions, preconditions and success checks; then OBJECTIVE.md, PUBLIC_RULES.md '
        'and LOCAL_RULES.md. Generic default orchestration and strict hillclimb compare mean '
        'team.score on three held-out seeds; any chef fault makes that match score zero. '
        'Self-test against your parent with four copies of each respective policy before delivery. '
        'Only agents/team/** is editable. Do not tune on seeds 101, 211, 307 or 1009.\n',encoding='utf-8')
    (destination/'context/task.json').write_text(json.dumps(dict(mode='joint',objective=objective)),encoding='utf-8')
    path = destination/'context/game.json'
    descriptor = json.loads(path.read_text())
    descriptor['implementation'] = 'examples.kitchen_coop.self_play:SelfPlayGame'
    descriptor['players'] = [dict(id=role,policy=POLICY) for role in ROLES]
    path.write_text(json.dumps(descriptor,ensure_ascii=False,indent=2),encoding='utf-8')
