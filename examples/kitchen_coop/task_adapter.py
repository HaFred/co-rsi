"""Task-owned cooperative kitchen execution and grading; group strategy stays generic."""

import hashlib
import json
import math
from pathlib import Path
import sys

from corsi.adapters.targets.games import Game, GameTarget, GameBenchmark
from corsi.substrate.configuration import fields, integer

ROLES = ('player_1', 'player_2', 'player_3', 'player_4')
VERSION = "local-kitchen-v2"
METRICS = {f"{role}.{key}": dict(unit=key, direction=direction, aggregation="mean", zero_is_failure=False)
           for role in (*ROLES, 'team') for key, direction in (("score", "maximize"), ("completion", "maximize"), ("faults", "minimize"))}
FAILURE = {key: 4. if key.endswith("faults") else 0. for key in METRICS}


def configuration(config):
    if config:
        raise ValueError('Formal kitchen shift has fixed empty configuration')
    return {}


class KitchenGame(Game):
    game_id = 'kitchen'
    execution_timeout = 600

    def prepare(self, workspace, evidence, public_input, rules):
        if public_input.get('rules', rules) != rules:
            raise ValueError('Target rules differ from frozen Benchmark conditions')
        group = public_input.get('optimization_group') or {}
        order = group.get('order', list(ROLES))
        if len(order) != 4 or set(order) != set(ROLES):
            raise ValueError('Kitchen requires four declared roles')
        policies = {p['id']: p['policy'] for p in self.describe(workspace)['players']}
        # The task owns the world seed; group seeds arrange seats, never alter evaluation games.
        request = dict(seed=self.world_seed(public_input), rules=rules,
            output=str(evidence.resolve()), roster=[dict(id=r,
            source=(workspace / policies[r]).read_text(encoding='utf-8')) for r in order])
        if 'practice_ticks' in public_input:
            request['practice_ticks'] = public_input['practice_ticks']
        return [sys.executable, str(workspace / 'context/match.py')], request

    def finish(self, result, request, evidence):
        if (result.get('complete') is not True or result.get('rules_version') != VERSION
            or result.get('seed') != request['seed'] or result.get('rules') != request['rules']
            or result.get('reason') not in ('shift_complete', 'practice_limit')
            or [p['id'] for p in result['roster']] != [p['id'] for p in request['roster']]
            or set(result['standings']) != {p['id'] for p in request['roster']}):
            raise ValueError('Invalid kitchen result identity or terminal state')
        expected_ticks = request.get('practice_ticks', 6300)
        if result['duration_ticks'] != expected_ticks or (expected_ticks == 6300 and result['reason'] != 'shift_complete'):
            raise ValueError('Truncated kitchen shift')
        for player, expected in zip(result['roster'], request['roster'], strict=True):
            if player['source_sha256'] != hashlib.sha256(expected['source'].encode()).hexdigest():
                raise ValueError('Wrong policy identity')
        return dict(result, replay=str(evidence / 'replay.json'), training=str(evidence / 'training.jsonl'))

    def viewer(self):
        return Path(__file__).with_name('viewer.html').read_text(encoding='utf-8')

    def practice(self, workspace, evidence, source, role, seed, order, ticks):
        result = self.run(workspace, evidence, dict(seed=seed,
            optimization_group=dict(order=order), practice_ticks=ticks), {}, policy_override={role: source})
        seat, trace = order.index(role), []
        for line in (evidence / 'training.jsonl').read_text().splitlines():
            event = json.loads(line)
            if event['type'] == 'decision' and event['seat'] == seat:
                observation = event['observation']
                trace.append(dict(tick=event['tick'], observation=observation,
                    action=event['action'], fault=event['fault']))
        return dict(schema_version=1, game_id=self.game_id, complete=True, rules_version=VERSION,
            role=role, seat=seat, seed=seed, duration_ticks=result['duration_ticks'], reason=result['reason'],
            standing=result['standings'][role], decisions=trace,
            policy_sha256=hashlib.sha256(source.encode()).hexdigest(), lifecycle=result['lifecycle'])


class Target(GameTarget):
    game_type = KitchenGame
    execution_timeout = 600

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return configuration(config)


class Benchmark(GameBenchmark):
    test_players = ROLES
    retry_safe = True
    grading_timeout = 10
    grader_id, runtime_id = VERSION + "-team-completion", VERSION + "-node-permission-fixed-seeds"
    metrics, failure_scores = METRICS, FAILURE

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return cls.normalize_game_config(config, configuration)

    @classmethod
    def prepare(cls, config, context):
        return cls.prepare_configured('kitchen', VERSION, config, configuration)

    @classmethod
    def from_runtime(cls, config, runtime):
        return cls()

    def grade(self, task, output, *, timeout):
        result = output["output"]
        if result.get("complete") is not True or result["rules_version"] != VERSION:
            raise ValueError("Cannot grade incomplete or incompatible match")
        if result.get('reason') != 'shift_complete' or result.get('duration_ticks') != 6300:
            raise ValueError('Practice fragments cannot be formally scored')
        scores = {role + "." + key: float(result["standings"][role][key])
                  for role in ROLES for key in ("score", "completion", "faults")}
        scores.update({'team.score': scores[ROLES[0] + '.score'],
                       'team.completion': scores[ROLES[0] + '.completion'],
                       'team.faults': sum(scores[r + '.faults'] for r in ROLES)})
        if any(not math.isfinite(v) or v < 0 for v in scores.values()):
            raise ValueError('Invalid team scores')
        return scores

    def aggregate(self, scores):
        if not scores:
            raise ValueError("No tank scores")
        return {key: sum(row[key] for row in scores) / len(scores) for key in METRICS}
