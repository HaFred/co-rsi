# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Task-owned match entry; imports game resources from the current snapshot."""
import asyncio
import json
from pathlib import Path
import random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from context.game.arena import play
from context.game.game import LANES, ROLES
from context.game.harness import validate, load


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
    sources = {p['id']:p['source'] for p in request.get('roster', [])}
    products = {name: (validate(json.loads(sources[name])) if name in sources else
                load(root / 'agents' / name))
                for name in order}
    plan = dict(seed=group['seed'], roles=roles, lineup=[lanes[name] for name in order],
                index=request['cohort'])
    record = await play(plan, products, mode=request['mode'], work=Path(request['output']),
                        decision_seconds=request['decision_seconds'], game_seconds=request['game_seconds'],
                        max_days=(1 if request.get('development') else 10),
                        decision_limit=(request.get('development_max_decisions',16) if request.get('development') else None),
                        evaluation_kind=('development' if request.get('development') else 'formal'))
    metrics = {}
    for seat, name in enumerate(order):
        wolf = roles[seat] == 'wolf'
        won = record['winner'] == ('wolf' if wolf else 'village')
        # Across all seat rotations each lane receives every task role.
        # Faction weights give equal weight to wolf and village win rates.
        metrics[name + '.balanced_win_rate'] = len(roles) / (2 * sum((role == 'wolf') == wolf for role in roles)) * won
    development_metrics = {}
    if request.get('development'):
        dead=set()
        for event in record['events']:
            if event['kind']=='dawn': dead.update(event.get('deaths',[]))
            if event['kind']=='exile': dead.add(event['seat'])
        for seat,name in enumerate(order):
            own={i for i,r in enumerate(roles) if (r=='wolf')==(roles[seat]=='wolf')}
            other=set(range(len(roles)))-own
            faction='wolf' if roles[seat]=='wolf' else 'village'
            score=(float(record['winner']==faction) if record['winner'] in ('wolf','village') else
                .5+.5*(len(dead&other)/len(other)-len(dead&own)/len(own)))
            development_metrics[name+'.development_score']=score
    return dict(metrics=metrics, development_metrics=development_metrics,
                evaluation_kind=record['evaluation_kind'],winner=record['winner'], reason=record['reason'], mode=record['mode'],
                replay=str(Path(request['output']) / 'replay.json'),
                faults=sum(event['kind'] == 'fault' for event in record['events']))


if __name__ == '__main__':
    print(json.dumps(asyncio.run(match(json.load(sys.stdin)))), flush=True)
