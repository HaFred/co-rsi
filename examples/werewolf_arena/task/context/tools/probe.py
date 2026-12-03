# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Optional local feedback; never calls platform formal evaluation or Gate."""
import asyncio
import json
import os
from pathlib import Path
import secrets
import tempfile
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from match import match


if __name__ == '__main__':
    runtime = json.loads(Path('context/runtime.json').read_text(encoding='utf-8'))
    order = [lane['id'] for lane in runtime['lanes']]
    with tempfile.TemporaryDirectory(prefix='werewolf-local-probe-') as output:
        value = asyncio.run(match(dict(group=dict(order=order, seed=secrets.randbits(32)), cohort=0,
            mode='native', decision_seconds=runtime['decision_seconds'], game_seconds=runtime['game_seconds'],
            development=True,development_max_decisions=16,
            output=output)))
        value.update(kind='local_training_only', agent=os.environ['CORSI_ACTIVE_AGENT'])
        replay = json.loads(Path(value['replay']).read_text(encoding='utf-8'))
        value['training_record'] = {key: replay[key] for key in ('seed', 'lineup', 'winner', 'reason')}
        seat=order.index(os.environ['CORSI_ACTIVE_AGENT'])
        value['training_record']['own_role']=replay['roles'][seat]
        value['training_record']['events'] = [{key: item for key, item in event.items() if key != 'evidence'}
                                            for event in replay['events'] if event.get('visibility') in ('public',seat)]
        value['development_score']=value['development_metrics'][os.environ['CORSI_ACTIVE_AGENT']+'.development_score']
        value.pop('metrics',None)
        value.pop('development_metrics',None)
        value.pop('replay', None)  # Never hand a native session tree to the optimizer.
    print(json.dumps(value), flush=True)
