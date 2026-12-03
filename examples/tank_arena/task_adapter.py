"""Task-owned tank execution and grading; group strategy stays generic."""

import hashlib
import json
import math
from pathlib import Path
import sys

from corsi.adapters.targets.games import Game, GameTarget, GameBenchmark
from corsi.substrate.configuration import fields, integer

ROLES = ("hunter", "collector", "guardian", "tactician")
VERSION = "local-tank-v1"
METRICS = {f"{role}.{key}": dict(unit=key, direction=direction, aggregation="mean", zero_is_failure=False)
           for role in ROLES for key, direction in (("rank", "minimize"), ("score", "maximize"), ("faults", "minimize"))}
FAILURE = {key: 5. if key.endswith("rank") else 1. if key.endswith("faults") else 0. for key in METRICS}


def configuration(config):
    value = fields(config, dict(map_size=21, max_ticks=1200, lives=3))
    integer(value["map_size"], "map_size", 17)
    integer(value["max_ticks"], "max_ticks", 300)
    integer(value["lives"], "lives", 1)
    if value["map_size"] not in range(17, 26, 2) or value["max_ticks"] > 1200 or value["lives"] > 5:
        raise ValueError("Invalid tank rules")
    return value


class TankGame(Game):
    game_id = 'tank'

    def prepare(self, workspace, evidence, public_input, rules):
        if public_input.get('rules', rules) != rules:
            raise ValueError('Target rules differ from frozen Benchmark conditions')
        group = public_input.get('optimization_group') or {}
        order = group.get('order', list(ROLES))
        if len(order) != 4 or set(order) != set(ROLES):
            raise ValueError('Tank arena requires four declared roles')
        request = dict(seed=self.world_seed(public_input), rules=rules,
            output=str(evidence.resolve()), roster=[dict(id=r,
            source=(workspace / f'agents/{r}/policy.js').read_text(encoding='utf-8')) for r in order])
        return [sys.executable, str(workspace / 'context/match.py')], request

    def finish(self, result, request, evidence):
        if (result.get('complete') is not True or result.get('rules_version') != VERSION
            or result.get('seed') != request['seed'] or result.get('rules') != request['rules']
            or result.get('reason') not in ('time_limit', 'last_standing')
            or [p['id'] for p in result['roster']] != [p['id'] for p in request['roster']]
            or set(result['standings']) != {p['id'] for p in request['roster']}):
            raise ValueError('Invalid tank result identity or terminal state')
        if result['reason'] == 'time_limit' and result['duration_ticks'] != request['rules']['max_ticks']:
            raise ValueError('Truncated tank match')
        for player, expected in zip(result['roster'], request['roster'], strict=True):
            if player['source_sha256'] != hashlib.sha256(expected['source'].encode()).hexdigest():
                raise ValueError('Wrong policy identity')
        return dict(result, replay=str(evidence / 'replay.json'), training=str(evidence / 'training.jsonl'))

    def viewer(self):
        return Path(__file__).with_name('viewer.html').read_text(encoding='utf-8')

    def practice(self, workspace, evidence, source, role, seed, order, ticks):
        result = self.run(workspace, evidence, dict(seed=seed,
            optimization_group=dict(order=order)), configuration(dict(max_ticks=ticks)), policy_override={role: source})
        seat, trace, terrain = order.index(role), [], None
        for line in (evidence / 'training.jsonl').read_text().splitlines():
            event = json.loads(line)
            if event['type'] == 'decision' and event['seat'] == seat:
                observation = event['observation']
                terrain = observation.get('map', terrain)
                trace.append(dict(tick=event['tick'], observation=dict(observation, map=terrain),
                    action=event['action'], fault=event['fault']))
        return dict(schema_version=1, game_id=self.game_id, complete=True, rules_version=VERSION,
            role=role, seat=seat, seed=seed, duration_ticks=result['duration_ticks'], reason=result['reason'],
            standing=result['standings'][role], decisions=trace,
            policy_sha256=hashlib.sha256(source.encode()).hexdigest(), lifecycle=result['lifecycle'])


class Target(GameTarget):
    game_type = TankGame

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return configuration(config)


class Benchmark(GameBenchmark):
    test_players = ROLES
    validation_seeds = (101, 211, 307)
    test_seeds = (1009, 2017, 3011)
    retry_safe = True
    grading_timeout = 10
    grader_id, runtime_id = VERSION + "-rank-score", VERSION + "-node-permission"
    metrics, failure_scores = METRICS, FAILURE

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return cls.normalize_game_config(config, configuration)

    @classmethod
    def prepare(cls, config, context):
        return cls.prepare_configured('tank', VERSION, config, configuration)

    @classmethod
    def from_runtime(cls, config, runtime):
        return cls()

    def grade(self, task, output, *, timeout):
        result = output["output"]
        if result.get("complete") is not True or result["rules_version"] != VERSION:
            raise ValueError("Cannot grade incomplete or incompatible match")
        scores = {role + "." + key: float(result["standings"][role][key])
                  for role in ROLES for key in ("rank", "score", "faults")}
        if any(not math.isfinite(v) or v < 0 for v in scores.values()) or any(
            not 1 <= scores[role + ".rank"] <= 4 for role in ROLES):
            raise ValueError("Invalid tank scores")
        return scores

    def aggregate(self, scores):
        if not scores:
            raise ValueError("No tank scores")
        return {key: sum(row[key] for row in scores) / len(scores) for key in METRICS}
