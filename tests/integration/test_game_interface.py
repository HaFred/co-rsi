"""Current shared game contracts: fixed datasets, private practice and selected replay."""

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from corsi.adapters.targets.games import GameBenchmark

ROOT = Path(__file__).resolve().parents[2]


def test_algorithm_labels_follow_owned_metadata_without_renaming_ids(tmp_path):
    from corsi.adapters.targets.games import Game
    player = tmp_path / 'agents/example'
    player.mkdir(parents=True)
    descriptor = dict(players=[dict(id='example', policy='agents/example/policy.js')])
    (player / 'metadata.json').write_text(json.dumps(dict(display_name='Beam Search v3')))
    assert Game.player_labels(tmp_path, descriptor) == {'example':'Beam Search v3'}



@pytest.mark.parametrize('game_id', ['tank', 'tetris', 'kitchen'])
def test_game_run_and_practice_use_same_public_contract(tmp_path, game_id):
    from examples.tank_arena.task_adapter import TankGame
    from examples.artifact_optimization.tetris_task import TetrisGame
    from examples.kitchen_coop.task_adapter import KitchenGame
    game = {'tank':TankGame, 'tetris':TetrisGame, 'kitchen':KitchenGame}[game_id]()
    workspace = ROOT / ('examples/tank_arena/task' if game_id == 'tank' else
                        'examples/kitchen_coop/task' if game_id == 'kitchen' else
                        'examples/artifact_optimization/tasks/tetris_legacy_six')
    descriptor = json.loads((workspace / 'context/game.json').read_bytes())
    roles = [p['id'] for p in descriptor['players']]
    role = roles[0]
    actions = dict(tank=dict(commands=[dict(type='wait')]), tetris=dict(index=0), kitchen={})
    source = ("export function act(o,s){return {action:{commands:[{type:s.commands.find(c=>c==='wait')}]}};}"
              if game_id == 'tank' else 'export function act(o,s){return {action:'+json.dumps(actions[game_id])+'};}')
    result = game.practice(workspace, tmp_path / 'evidence', source, role, 17, roles, 300)
    assert result['schema_version'] == 1 and result['game_id'] == game_id
    assert result['complete'] and result['decisions'] and result['standing']
    assert result['lifecycle']['scope_closed']
    assert all({'tick', 'observation', 'action', 'fault'} <= d.keys() for d in result['decisions'])
    assert all(d['action'] == actions[game_id] for d in result['decisions'])
    assert not any('source' in d for d in result['decisions'])
    manifest = game.publish(result, tmp_path / 'evidence', tmp_path / 'run', 'a' * 64, 'showcase')
    exported = json.loads((tmp_path / 'run' / manifest).read_bytes())
    assert exported['snapshot_id'] == 'a' * 64 and exported['game_id'] == game_id
    html = (tmp_path / 'run' / manifest).with_name('replay.html').read_text(encoding='utf-8')
    assert '__REPLAY_DATA__' not in html
    assert 'requestAnimationFrame' in html




def load_game_reader():
    spec = importlib.util.spec_from_file_location('game_reader_test', ROOT / 'plugins/rsi-lab/tools/rsi_lab_game.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_independent_showcase_is_preferred_to_newer_scored_replay(tmp_path):
    reader = load_game_reader()
    snapshot = 'a' * 64
    for name, purpose in [('old-showcase', 'showcase'), ('new-test', 'evaluation')]:
        folder = tmp_path / 'game-rollouts' / snapshot / name
        folder.mkdir(parents=True)
        (folder / 'manifest.json').write_text(json.dumps(dict(schema_version=1,
            complete=True, snapshot_id=snapshot, game_id='kitchen', seed=23,
            purpose=purpose, split=None if purpose == 'showcase' else 'test')))
    metadata = reader.status(tmp_path, dict(result=dict(selected_version=snapshot)))
    assert metadata['purpose'] == 'showcase' and metadata['split'] is None
    assert reader.find(tmp_path, snapshot)[0].parent.name == 'old-showcase'
    missing = reader.status(tmp_path, dict(group_selected_version='b'*64))
    assert missing['ready'] is False and missing['snapshot_id']=='b'*64




def test_replay_checks_digest_and_rejects_a_changed_selected_version(tmp_path):
    import hashlib
    reader = load_game_reader()
    snapshot = 'a' * 64
    folder = tmp_path / 'game-rollouts' / snapshot / 'match'
    folder.mkdir(parents=True)
    data = b'<html>trusted replay</html>'
    (folder / 'replay.html').write_bytes(data)
    (folder / 'manifest.json').write_text(json.dumps(dict(schema_version=1, game_id='tank', snapshot_id=snapshot,
        complete=True, files={'replay.html':dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())})))
    class Error(RuntimeError):
        def __init__(self, code, message):
            self.code = code
    core = SimpleNamespace(LabError=Error, describe_run=lambda *a:dict(run_dir=str(tmp_path),
        game_replay=dict(snapshot_id=snapshot, ready=True, game_id='tank')))
    assert reader.replay(core, tmp_path, 'run', snapshot)['html'] == data.decode()
    with pytest.raises(Error) as changed:
        reader.replay(core, tmp_path, 'run', 'b' * 64)
    assert changed.value.code == 'GAME_VERSION_CHANGED'
    (folder / 'replay.html').write_text('changed')
    with pytest.raises(Error) as corrupt:
        reader.replay(core, tmp_path, 'run', snapshot)
    assert corrupt.value.code == 'GAME_REPLAY_INVALID'


def test_werewolf_preview_publishes_standard_game_artifact(tmp_path):
    from examples.werewolf_arena.task_adapter import WerewolfGame
    workspace = Path(__file__).resolve().parents[2]/'examples/werewolf_arena/task'
    game=WerewolfGame()
    result=game.run(workspace,tmp_path/'evidence',dict(seed=99),
                    dict(mode='preview',decision_seconds=2,game_seconds=30))
    assert result['complete'] and result['mode']=='preview'
    assert result['token_usage']['complete'] and result['token_usage']['call_count']==0
    assert result['lifecycle']['scope_closed'] and len(result['roster'])==6
    manifest=game.publish(result,tmp_path/'evidence',tmp_path/'run','a'*64,'preview-showcase',purpose='showcase')
    value=json.loads((tmp_path/'run'/manifest).read_text())
    assert value['game_id']=='werewolf' and value['seed']==99
    assert value['purpose']=='showcase'


class Benchmark(GameBenchmark):
    grader_id, runtime_id = 'example-grade', 'example-engine'
    metrics, failure_scores = {'team.score': {}}, {'team.score': 0}


def test_split_sizes_can_differ_by_game_but_lists_are_explicit():
    seeds = dict(train=[31,32], val=[41], test=[51,52,53,54])
    config = Benchmark.normalize_game_config(dict(seed_sets=seeds), lambda c: dict(c))
    prepared = Benchmark.prepare_configured('slow-game', 'v1', config, lambda c: dict(c))
    assert [t['public_input']['seed'] for t in prepared['tasks']] == [31,32,41,51,52,53,54]
    assert prepared['conditions']['execution']['rules'] == {}
    assert config['seed_sets'] == seeds
    with pytest.raises(ValueError):
        Benchmark.seed_sets(dict(train=[31], val=[31], test=[51]))


def test_fixed_group_evaluation_plan_across_rounds():
    from examples.kitchen_coop.task_adapter import Benchmark, ROLES
    from library.common.orchestrators.artifact_group import Orchestrator, _tasks, normalize_config
    plans = []
    class StopAtEvaluation(Exception):
        pass
    class Runtime:
        run_id = 'offline-seed-test'
        tasks = [SimpleNamespace(**t, seed=t['public_input']['seed'])
                 for t in Benchmark.prepare({}, None)['tasks']]
        def load_record(self, key):
            return None
        def record(self, key, value):
            plans.append(value)
            return value
        def evaluate(self, *args, **kwargs):
            raise StopAtEvaluation
    config = normalize_config(dict(evaluation_seed=17))
    for index in (0, 7):
        with pytest.raises(StopAtEvaluation):
            Orchestrator().round(Runtime(), f'round-{index}', index, 'parent',
                                 [dict(id=r) for r in ROLES], {}, config, previous=None)
    assert plans[0]['seed'] == plans[1]['seed'] == 17
    assert plans[0]['orders'] == plans[1]['orders']
    for plan in plans:
        tasks = _tasks(Runtime(), plan)
        assert len(tasks) == 12
        assert [t.public_input['seed'] for t in tasks] == [101]*4 + [211]*4 + [307]*4


def test_game_execution_respects_declared_and_request_limits(monkeypatch,tmp_path):
    import importlib
    from corsi.adapters.targets.games import Game
    module=importlib.import_module('corsi.adapters.targets.games.game')
    observed=[]
    class Process:
        state={'scope_closed':True}
        process=SimpleNamespace(returncode=0)
        async def execute(self,*args,**kwargs):
            observed.append(kwargs['timeout'])
            return b'{}',b''
    class ExampleGame(Game):
        game_id='example'
        def prepare(self,*args):return ['unused'],{}
        def finish(self,*args):return {}
        def practice(self,*args):raise NotImplementedError
    monkeypatch.setattr(module,'ProcessRun',Process)
    (tmp_path/'context').mkdir()
    (tmp_path/'context/game.json').write_text(json.dumps(dict(
        protocol='corsi-game/1',game_id='example',players=[])))
    game=ExampleGame()
    game.run(tmp_path,tmp_path/'default',{}, {})
    game.execution_timeout=600
    game.run(tmp_path,tmp_path/'kitchen',{}, {})
    game.run(tmp_path,tmp_path/'capped',{}, {},timeout=1000)
    game.run(tmp_path,tmp_path/'short',{}, {},timeout=30)
    assert observed==[180,600,600,30]



def test_game_presets_freeze_validation_test_worlds_and_rotations(tmp_path):
    import importlib
    cases = [
        ('examples.tank_arena.task_adapter','examples/tank_arena/task','TankGame',{},[101,211,307],[1009,2017,3011],12),
        ('examples.kitchen_coop.task_adapter','examples/kitchen_coop/task','KitchenGame',{},[101,211,307],[1009],4),
        ('examples.artifact_optimization.tetris_task','examples/artifact_optimization/tasks/tetris_legacy_six','TetrisGame',{},[101,211,307],[1009,2017,3011],18),
        ('examples.werewolf_arena.task_adapter','examples/werewolf_arena/task','WerewolfGame',{'cohorts':1},[101],[1009],6),
    ]
    for module_name,source,game_name,config,valid,test,test_games in cases:
        module=importlib.import_module(module_name)
        tasks=module.Benchmark.prepare(config,None)['tasks']
        assert [t['public_input']['seed'] for t in tasks if t['split']=='val']==valid, module_name
        heldout=[t for t in tasks if t['split']=='test']
        assert {t['public_input']['seed'] for t in heldout}==set(test), module_name
        assert len(heldout)==test_games and len({t['content_id'] for t in tasks})==len(tasks)
        workspace=ROOT/source
        descriptor=json.loads((workspace/'context/game.json').read_bytes())
        order=[player['id'] for player in descriptor['players']]
        evidence=tmp_path/game_name; evidence.mkdir()
        _,request=getattr(module,game_name)().prepare(workspace,evidence,
            dict(seed=101,optimization_group=dict(seed=999,order=order)),{})
        assert request.get('seed',request.get('group',{}).get('seed'))==101, module_name


def test_runtime_propagates_custom_holdouts_to_private_practice():
    from corsi.orchestration.runtime import OrchestrationRuntime
    runtime = object.__new__(OrchestrationRuntime)
    runtime._kernel = SimpleNamespace(
        config=dict(primary_metric=None, run_seed=0), archive=SimpleNamespace(run_id='run'),
        tasks=[SimpleNamespace(split=split, public_input=dict(seed=seed))
               for split, seed in [('train', 17), ('val', 401), ('test', 503)]])
    context = runtime.context('attempt-0')
    assert json.loads(context.config['forbidden_practice_seeds']) == [401, 503]


def test_incomplete_game_cannot_publish_commit_marker(tmp_path):
    from examples.tank_arena.task_adapter import TankGame
    with pytest.raises(ValueError, match='completed games'):
        TankGame().publish(dict(complete=False), tmp_path, tmp_path / 'run', 'a' * 64, 'invalid')
    assert not list(tmp_path.rglob('manifest.json'))


def test_game_target_executes_frozen_snapshot_scores_and_publishes(tmp_path):
    from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore
    from examples.tank_arena.task_adapter import Target, Benchmark
    source = ROOT / 'examples/tank_arena/task'
    run = tmp_path / 'run'
    store = SnapshotStore(run, FileRules(lambda path: True, 'game-contract-test'))
    paths = [p.relative_to(source).as_posix() for p in source.rglob('*')
             if p.is_file() and '__pycache__' not in p.parts]
    snapshot = store.capture(source, paths)
    rules = dict(map_size=21, max_ticks=300, lives=3)
    target = Target.from_runtime(rules, dict(directory=str(run)))
    task = SimpleNamespace(task_id='tank-test', content_id='tank-test-101', split='val',
                           public_input=dict(seed=101, rules=rules))
    result = target.execute(snapshot.snapshot_id, task, timeout=60)
    assert result['status'] == 'completed'
    assert result['token_usage']['call_count'] == 0
    scores = Benchmark.from_runtime(rules, {}).grade(task, result, timeout=10)
    assert scores and all(value >= 0 for value in scores.values())
    manifest = json.loads((run / result['output']['rollout']).read_bytes())
    assert manifest['complete'] and manifest['snapshot_id'] == snapshot.snapshot_id
    assert manifest['seed'] == 101 and manifest['split'] == 'val'
    assert result['output']['lifecycle']['scope_closed']
