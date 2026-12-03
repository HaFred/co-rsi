# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Task-owned legacy Tetris evaluation and learning-delivery requirements."""

import hashlib
import json
import math
import shutil
from pathlib import Path

from corsi.adapters.targets.games import Game, GameTarget, GameBenchmark
from corsi.substrate.configuration import fields
from examples.artifact_optimization.tasks.tetris_legacy_six.context.tools.tetris_arena.league import (
    LANES,
    RULES,
    standings,
)

METRICS = {
    name + "." + key: dict(unit=key, direction=direction, aggregation="mean", zero_is_failure=False)
    for name in LANES
    for key, direction in [("rank", "minimize"), ("survival_ticks", "maximize")]
}
FAILURE = {key: 7.0 if key.endswith(".rank") else 0.0 for key in METRICS}


def learning_evidence(root, role):
    """Require a completed training checkpoint/export and matching actual probe."""
    if role not in ("distillation", "self-play"):
        return dict(required=False, passed=True)
    reports = []
    for path in Path(root).rglob("report.json"):
        try:
            reports.append((path, json.loads(path.read_bytes())))
        except (ValueError, OSError):
            continue
    for path, report in reports:
        losses = report.get("losses") or report.get("loss_history") or []
        checkpoint, policy = path.parent / "model.pt", path.parent / "policy.mjs"
        if (
            report.get("mode") == "probe"
            or report.get("complete") is not True
            or not losses
            or not isinstance(losses, list)
            or any(type(v) not in (int, float) or not math.isfinite(v) for v in losses)
            or not checkpoint.is_file()
            or not checkpoint.stat().st_size
            or not policy.is_file()
        ):
            continue
        if role == "distillation" and not report.get("examples"):
            continue
        if role == "self-play" and not report.get("episodes"):
            continue
        digest = hashlib.sha256(policy.read_bytes()).hexdigest()
        for probe, value in reports:
            if (
                value.get("mode") == "probe"
                and value.get("complete") is True
                and value.get("episodes")
                and value.get("policy_sha256") == digest
            ):
                return dict(
                    required=True,
                    passed=True,
                    training=str(path),
                    probe=str(probe),
                    checkpoint=str(checkpoint),
                    export=str(policy),
                    export_sha256=digest,
                    losses=losses,
                    examples=report.get("examples"),
                    episodes=report.get("episodes"),
                )
    return dict(
        required=True,
        passed=False,
        reason="Missing completed training/checkpoint/export and matching probe",
    )


class TetrisGame(Game):
    game_id = 'tetris'

    def prepare(self, workspace, evidence, public_input, rules):
        plan = public_input.get('optimization_group') or dict(seed=public_input.get('seed', 17), order=list(LANES))
        order = plan['order']
        if len(order) != 6 or set(order) != set(LANES):
            raise ValueError('Tetris requires the six declared players')
        tools = workspace / 'context/tools'
        for source, name in [(tools / 'tetris_arena/arena.mjs', 'arena.mjs'),
            (tools / 'tetris_battle/policy-host.mjs', 'policy-host.mjs'),
            (workspace / 'context/game/engine.js', 'engine.mjs')]:
            shutil.copyfile(source, evidence / name)
        seed = self.world_seed(public_input)
        request = dict(seed=seed, roster=[dict(id=r,
            source=(workspace / f'agents/{r}/policy.mjs').read_text(encoding='utf-8')) for r in order],
            training=True, **dict(RULES, **rules))
        return ['node', str(evidence / 'arena.mjs')], request

    def finish(self, game, request, evidence):
        record = game['record']
        end = record['durationTicks']
        if set(game['eliminations']) != {p['id'] for p in request['roster']} or record['seed'] != request['seed']:
            raise ValueError('Tetris result identity mismatch')
        if not game['invalid'] and not record['result']['finished'] and end != request['maxTicks']:
            raise ValueError('Truncated Tetris match')
        scores = None if game['invalid'] else standings(end, game['eliminations'], record['result']['winnerId'])
        (evidence / 'replay.json').write_text(json.dumps(game), encoding='utf-8')
        return dict(standings=scores, invalid=game['invalid'], replay=str(evidence / 'replay.json'),
            duration_ticks=end, complete=not bool(game['invalid']))

    def practice(self, workspace, evidence, source, role, seed, order, ticks):
        result = self.run(workspace, evidence, dict(seed=seed, optimization_group=dict(seed=seed, order=order)), dict(maxTicks=ticks), policy_override={role: source})
        replay = json.loads((evidence / 'replay.json').read_bytes())
        decisions = [dict(tick=d['tick'], observation=d['snapshot'],
            action_space=dict(type='discrete', actions=d['actions']), action=dict(index=d['index']),
            fault=d.get('error'), snapshot=d['snapshot'], actions=d['actions'], index=d['index'])
            for d in replay['decisions'] if d['player'] == role and 'snapshot' in d]
        return dict(schema_version=1, game_id=self.game_id, complete=result['complete'], role=role,
            seat=order.index(role), seed=seed, duration_ticks=result['duration_ticks'],
            standing=(result['standings'] or {}).get(role), decisions=decisions,
            policy_sha256=hashlib.sha256(source.encode()).hexdigest(), lifecycle=result['lifecycle'])


class Target(GameTarget):
    game_type = TetrisGame

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return fields(config, {})


class Benchmark(GameBenchmark):
    test_players = tuple(LANES)
    validation_seeds = (101, 211, 307)
    test_seeds = (1009, 2017, 3011)
    retry_safe = True
    grading_timeout = 10
    grader_id, runtime_id = "legacy-tetris-rank-survival-v1", "legacy-tetris-18000ticks-100ms-v1"
    metrics, failure_scores = METRICS, FAILURE

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return cls.normalize_game_config(config, lambda value: fields(value, {}))

    @classmethod
    def prepare(cls, config, context):
        return cls.prepare_configured('tetris', 'tetris-legacy-v1', config, lambda value: (fields(value, {}), RULES)[1])

    @classmethod
    def from_runtime(cls, config, runtime):
        return cls()

    def grade(self, task, output, *, timeout):
        return {
            name + "." + key: float(row[key])
            for name, row in output["output"]["standings"].items()
            for key in ("rank", "survival_ticks")
        }

    def aggregate(self, scores):
        return {name: sum(row[name] for row in scores) / len(scores) for name in METRICS}
