# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import time

import pytest

from examples.werewolf_arena.managed import recipe, TASK
from corsi.kernel.recipe import normalize_recipe
from corsi.kernel.assembly import create_run
from corsi.substrate.evaluation.evaluator import Task
from examples.werewolf_arena.task_adapter import Target as WerewolfTarget
from examples.werewolf_arena.task_adapter import METRICS
from corsi.substrate.evaluation.evaluator import AdapterError


@pytest.mark.usefixtures('local_component_checks')
def test_shared_werewolf_failure_stops_other_candidates_and_reaps_workers(tmp_path):
    config = recipe(TASK, rounds=1, games=6, mode='preview', optimizer_workers=2, rollout_workers=4)
    config['target']['adapter']['module'] = __name__
    with create_run(normalize_recipe(config, base_dir=tmp_path), run_dir=tmp_path / 'run') as run:
        kernel = run._kernel
        requests = [dict(evaluation_id='first', snapshot_id=run.root_id, split='val', tasks_override=(
            Task('fatal', 'fatal', 'val', dict(fatal=True)), Task('long', 'long', 'val', {}))),
            dict(evaluation_id='second', snapshot_id=run.root_id, split='val', tasks_override=(
            Task('other-1', 'other-1', 'val', {}), Task('other-2', 'other-2', 'val', {})))]
        started = time.monotonic()
        with pytest.raises(RuntimeError, match='Shared evaluation facility failed'):
            kernel.evaluate_many(requests, parallelism=4)
        assert time.monotonic() - started < 25  # Peers would otherwise sleep 30 seconds.
        assert kernel.coordinator.calls == [] and kernel.coordinator.executions == []


class Target(WerewolfTarget):
    def execute(self, snapshot_id, task, *, timeout):
        if task.public_input.get('fatal'):
            raise AdapterError('Controlled Werewolf rollout failure', fatal=True)
        time.sleep(30)
        return dict(status='completed', output=dict(metrics={key: 0. for key in METRICS}), elapsed=30.)
