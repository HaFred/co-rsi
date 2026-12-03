# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Task-owned native harness execution and balanced faction win-rate grading."""
import asyncio
import hashlib
import json
import os
from pathlib import Path
import sys
import time

from corsi.substrate.configuration import fields
from corsi.substrate.process.supervision import ProcessRun
from corsi.substrate.storage.snapshot_store import SnapshotStore, FileRules
from .game import LANES
from corsi.substrate.process.slots import resource_slot
from corsi.adapters.targets.games import Game as GameInterface, GameTarget, GameBenchmark

METRICS = {lane['id'] + '.balanced_win_rate': dict(unit='rate', direction='maximize',
    aggregation='mean', zero_is_failure=False) for lane in LANES}
FAILURE = dict.fromkeys(METRICS, 0.)


class WerewolfGame(GameInterface):
    game_id = 'werewolf'
    execution_timeout = 3630
    output_limit = 1024*1024

    def execution_environment(self):
        return dict(os.environ, PYTHONDONTWRITEBYTECODE='1')

    def working_directory(self, workspace, evidence):
        return workspace

    def requires_managed_model_calls(self, rules):
        return rules.get('mode', 'native') == 'native'

    def prepare(self, workspace, evidence, public_input, rules):
        from .task.context.game.harness import load, dumps
        config = Target.normalize_config(rules, base_dir=None)
        order = (public_input.get('optimization_group') or {}).get('order', [p['id'] for p in LANES])
        if len(order) != len(LANES) or set(order) != {p['id'] for p in LANES}:
            raise ValueError('Task requires the declared harness agents')
        payload = dict({k:v for k,v in config.items() if k not in ('resource_directory','resource_slots')},
            development=public_input.get('evaluation_purpose')=='development',
            group=dict(seed=self.world_seed(public_input), order=order),
            cohort=public_input.get('cohort', 0), output=str(evidence.resolve()),
            roster=[dict(id=name, source=dumps(load(workspace/'agents'/name))) for name in order])
        return [sys.executable, str(workspace/'context/tools/match.py')], payload

    def finish(self, output, request, evidence):
        record = json.loads((evidence/'replay.json').read_bytes())
        from .task.context.game.harness import digest
        expected = {p['id']:digest(json.loads(p['source'])) for p in request['roster']}
        if (set(output['metrics']) != set(METRICS) or output['mode'] != request['mode']
            or record['seed'] != request['group']['seed'] or record['products'] != expected
            or [p['id'] for p in record['lineup']] != request['group']['order']):
            raise ValueError('Werewolf result identity mismatch')
        expected_kind='development' if request['development'] else 'formal'
        if record.get('evaluation_kind') != expected_kind or output.get('evaluation_kind') != expected_kind:
            raise ValueError('Development and formal results cannot be interchanged')
        from corsi.adapters.targets.games.usage import aggregate_calls
        audits = [json.loads(path.read_bytes()).get('usage') for path in evidence.glob('seat-*/audit-*.json')]
        usage = aggregate_calls(audits, expected_calls=(0 if request['mode']=='preview' else record['player_calls']))
        usage.update(provider='native_gameplay', model=os.environ.get('MODEL_NAME', ''))
        return dict(output, complete=True, token_usage=usage, duration_ticks=len(record['events']),
            roster=[dict(id=p['id'],source_sha256=hashlib.sha256(p['source'].encode()).hexdigest()) for p in request['roster']])

    def run(self, workspace, evidence, public_input, rules, *, timeout=None, policy_override=None):
        config = Target.normalize_config(rules, base_dir=None)
        started = time.monotonic()
        limit = timeout or self.execution_timeout
        with resource_slot(config['resource_directory'], config['resource_slots'], deadline=started+limit):
            admitted = time.time()
            result = super().run(workspace, evidence, public_input, config,
                timeout=limit-(time.monotonic()-started), policy_override=policy_override)
        return dict(result, admitted_at=admitted)

    def practice(self, workspace, evidence, source, role, seed, order, ticks):
        if role not in {p['id'] for p in LANES} or set(order) != {p['id'] for p in LANES}:
            raise ValueError('Unknown Harness role')
        from .task.context.game.harness import load, dumps
        if (workspace/'agents'/role/'system.md').is_file():
            product = load(workspace/'agents'/role)
            product['system'] = source
            source = dumps(product)
        else:
            json.loads(source)
        result = self.run(workspace, evidence, dict(seed=seed,evaluation_purpose='development',
            optimization_group=dict(order=order)), {}, policy_override={role:source})
        record = json.loads((evidence/'replay.json').read_bytes())
        seat = order.index(role)
        visible = [{k:v for k,v in e.items() if k != 'evidence'} for e in record['events']
                   if e.get('visibility') in ('public', seat)]
        return dict(schema_version=1,game_id=self.game_id,complete=True,role=role,seat=seat,
            seed=seed,duration_ticks=result['duration_ticks'],
            standing=dict(development_score=result['development_metrics'][role+'.development_score']),
            evaluation_kind='development',
            decisions=visible,lifecycle=result['lifecycle'])

    def viewer(self):
        return Path(__file__).with_name('viewer.html').read_text(encoding='utf-8')


class Target(GameTarget):
    retry_safe = True
    game_type = WerewolfGame
    execution_timeout = 3630

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        result = fields(config, dict(mode='native', decision_seconds=120, game_seconds=3600,
                                    resource_directory=None, resource_slots=1,development_max_decisions=16))
        if result['mode'] not in ('preview', 'native') or min(result['decision_seconds'], result['game_seconds']) <= 0:
            raise ValueError('Invalid task mode or game limits')
        if type(result['development_max_decisions']) is not int or result['development_max_decisions']<1:
            raise ValueError('development_max_decisions must be positive')
        return result


class Benchmark(GameBenchmark):
    retry_safe = True
    grading_timeout = 10
    grader_id, runtime_id = 'werewolf-balanced-v2', 'werewolf-six-guard-official-codex-v3'
    metrics, failure_scores = METRICS, FAILURE

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        config = dict(config)
        overrides = config.pop('seed_sets', None)
        value = fields(config, dict(cohorts=4))
        if type(value['cohorts']) is not int or value['cohorts'] < 1:
            raise ValueError('cohorts must be positive')
        if overrides is not None:
            base = dict(train=[17], val=[101+i for i in range(value['cohorts'])], test=[1009+i for i in range(value['cohorts'])])
            base.update(overrides)
            value['seed_sets'] = cls.seed_sets(base)
        return value

    @classmethod
    def prepare(cls, config, context):
        config = cls.normalize_config(config, base_dir=None)
        cohorts = config['cohorts']
        seeds = config.get('seed_sets') or dict(train=[17],
            val=[101+i for i in range(cohorts)], test=[1009+i for i in range(cohorts)])
        value = cls.prepare_game('werewolf','werewolf-v2',{},seed_sets=seeds)
        tasks = []
        for task in value['tasks']:
            task['public_input']['cohort'] = 0
            if task['split'] != 'test':
                tasks.append(task)
                continue
            order = [p['id'] for p in LANES]
            for seat in range(len(order)):
                child = dict(task,task_id=task['task_id']+f'@seat-{seat}',
                    content_id=task['content_id']+f'@seat-{seat}',
                    public_input=dict(task['public_input'],optimization_group=dict(
                        seed=17,order=order[seat:]+order[:seat])))
                tasks.append(child)
        value['tasks'] = tasks
        value['conditions']['execution'] = dict(cohorts=cohorts)
        return value

    @classmethod
    def from_runtime(cls, config, runtime):
        return cls()

    def grade(self, task, output, *, timeout):
        if output['output'].get('evaluation_kind')=='development':
            raise ValueError('Formal Benchmark requires a complete formal game')
        return output['output']['metrics']

    def aggregate(self, scores):
        return {key: sum(row[key] for row in scores)/len(scores) for key in METRICS}


class DevelopmentBenchmark(Benchmark):
    """Bounded self-tests: early faction survival proxy, never a win-rate audit."""
    grader_id = 'werewolf-development-proxy-v1'
    metrics = {lane['id']+'.development_score':dict(unit='score',direction='maximize',
        aggregation='mean',zero_is_failure=False) for lane in LANES}
    failure_scores = dict.fromkeys(metrics,0.)

    def grade(self,task,output,*,timeout):
        if (task.public_input.get('evaluation_purpose')!='development'
                or output['output'].get('evaluation_kind')!='development'):
            raise ValueError('Development Benchmark accepts only bounded self-tests')
        return output['output']['development_metrics']

    def aggregate(self,scores):
        return {key:sum(row[key] for row in scores)/len(scores) for key in self.metrics}
