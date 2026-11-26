# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Task-owned match entry; imports game resources from the current snapshot."""
import asyncio
import hashlib
import importlib.util
import json
from pathlib import Path
import random
import sys

if not __package__:
    # Standalone script launches still bind to the context in this snapshot.
    context_dir = Path(__file__).resolve().parents[1]
    identity = hashlib.sha256(str(context_dir).encode()).hexdigest()
    package = f"_corsi_werewolf_context_{identity}"
    spec = importlib.util.spec_from_file_location(
        package, context_dir / "__init__.py", submodule_search_locations=[str(context_dir)]
    )
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load Werewolf context from {context_dir}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[package] = module
    spec.loader.exec_module(module)
    __package__ = f"{package}.tools"

from ..game.arena import play
from ..game.game import LANES, ROLES
from ..game.harness import validate


async def match(request):
    root = Path.cwd()
    group = request['group']
    order = group['order']
    lanes = {lane['id']: lane for lane in LANES}
    if len(order) != len(lanes) or set(order) != set(lanes):
        raise ValueError('Task requires the declared harness agents')
    rng = random.Random(f"{group['seed']}:{request['cohort']}")
    roles = list(ROLES)
    rng.shuffle(roles)
    products = {name: validate(json.loads((root / f'agents/{name}/harness.json').read_text(encoding='utf-8')))
                for name in order}
    plan = dict(seed=rng.randrange(1, 2**32), roles=roles, lineup=[lanes[name] for name in order],
                index=request['cohort'])
    record = await play(plan, products, mode=request['mode'], work=Path(request['output']),
                        decision_seconds=request['decision_seconds'], game_seconds=request['game_seconds'])
    metrics = {}
    for seat, name in enumerate(order):
        wolf = roles[seat] == 'wolf'
        won = record['winner'] == ('wolf' if wolf else 'village')
        # Across all seat rotations each lane receives every task role.
        # Faction weights give equal weight to wolf and village win rates.
        metrics[name + '.balanced_win_rate'] = len(roles) / (2 * sum((role == 'wolf') == wolf for role in roles)) * won
    return dict(metrics=metrics, winner=record['winner'], reason=record['reason'], mode=record['mode'],
                replay=str(Path(request['output']) / 'replay.json'),
                faults=sum(event['kind'] == 'fault' for event in record['events']))


if __name__ == '__main__':
    sys.stdout.write(json.dumps(asyncio.run(match(json.load(sys.stdin)))) + "\n")
    sys.stdout.flush()
