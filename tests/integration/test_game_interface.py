"""Current shared game contracts: fixed datasets, private practice and selected replay."""

import importlib.util
import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from adapters.benchmarks.games.tasks import GameBenchmark
from corsi.adapters.benchmarks.binding import create_instance, resolve_type
from corsi.kernel.assembly import PreparationCall, _validate_prepared
from corsi.kernel.recipe import load_recipe

ROOT = Path(__file__).resolve().parents[2]


def game_workspace(tmp_path, game_id, source):
    workspace = tmp_path / game_id
    shutil.copytree(ROOT / source / "agents", workspace / "agents")
    shutil.copytree(ROOT / "adapters/benchmarks/games" / game_id / "context", workspace / "context",
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    if game_id == "kitchen":
        shutil.copytree(ROOT / source / "context", workspace / "context", dirs_exist_ok=True)
    return workspace


def test_algorithm_labels_follow_owned_metadata_without_renaming_ids(tmp_path):
    from corsi.adapters.targets.games import Game
    player = tmp_path / 'agents/example'
    player.mkdir(parents=True)
    descriptor = dict(players=[dict(id='example', policy='agents/example/policy.js')])
    (player / 'metadata.json').write_text(json.dumps(dict(display_name='Beam Search v3')))
    assert Game.player_labels(tmp_path, descriptor) == {'example':'Beam Search v3'}



@pytest.mark.parametrize('game_id', ['tank', 'tetris', 'kitchen'])
def test_game_run_and_practice_use_same_public_contract(tmp_path, game_id):
    from corsi.adapters.targets.games.kitchen import KitchenGame
    from corsi.adapters.targets.games.tank import TankGame
    from corsi.adapters.targets.games.tetris import TetrisGame
    game = {'tank':TankGame, 'tetris':TetrisGame, 'kitchen':KitchenGame}[game_id]()
    sources = {
        "tank": "examples/tank_arena/task",
        "tetris": "examples/artifact_optimization/tasks/tetris_legacy_six",
        "kitchen": "examples/kitchen_coop/task",
    }
    workspace = game_workspace(tmp_path, game_id, sources[game_id])
    descriptor = json.loads((workspace / 'context/game.json').read_bytes())
    roles = [p['id'] for p in descriptor['players']]
    role = roles[0]
    actions = dict(tank=dict(commands=[dict(type='wait')]), tetris=dict(index=0), kitchen={})
    source = (
        "export function act(o,s){return "
        "{action:{commands:[{type:s.commands.find(c=>c==='wait')}]}};}"
        if game_id == "tank"
        else "export function act(o,s){return {action:" + json.dumps(actions[game_id]) + "};}"
    )
    result = game.practice(workspace, tmp_path / 'evidence', source, role, 17, roles, 300)
    assert result['schema_version'] == 1 and result['game_id'] == game_id
    assert result['complete'] and result['decisions'] and result['standing']
    assert result['lifecycle']['scope_closed']
    assert all({'tick', 'observation', 'action', 'fault'} <= d.keys() for d in result['decisions'])
    assert all(d['action'] == actions[game_id] for d in result['decisions'])
    assert not any('source' in d for d in result['decisions'])
    manifest = game.publish(
        result, tmp_path / "evidence", tmp_path / "run", "a" * 64, "showcase", workspace=workspace
    )
    exported = json.loads((tmp_path / 'run' / manifest).read_bytes())
    assert exported['snapshot_id'] == 'a' * 64 and exported['game_id'] == game_id
    html = (tmp_path / 'run' / manifest).with_name('replay.html').read_text(encoding='utf-8')
    assert '__REPLAY_DATA__' not in html
    assert 'requestAnimationFrame' in html




def load_game_reader():
    spec = importlib.util.spec_from_file_location(
        "game_reader_test", ROOT / "plugins/rsi-lab/tools/rsi_lab_game.py"
    )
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
    (folder / "manifest.json").write_text(
        json.dumps(
            dict(
                schema_version=1,
                game_id="tank",
                snapshot_id=snapshot,
                complete=True,
                files={
                    "replay.html": dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
                },
            )
        )
    )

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
    from corsi.adapters.targets.games.werewolf import WerewolfGame
    workspace = game_workspace(tmp_path, 'werewolf', 'examples/werewolf_arena/task')
    game=WerewolfGame()
    result=game.run(workspace,tmp_path/'evidence',dict(seed=99),
                    dict(mode='preview',decision_seconds=2,game_seconds=30))
    assert result['complete'] and result['mode']=='preview'
    assert result['token_usage']['complete'] and result['token_usage']['call_count']==0
    assert result['lifecycle']['scope_closed'] and len(result['roster'])==6
    manifest=game.publish(result,tmp_path/'evidence',tmp_path/'run','a'*64,'preview-showcase',workspace=workspace,purpose='showcase')
    value=json.loads((tmp_path/'run'/manifest).read_text())
    assert value['game_id']=='werewolf' and value['seed']==99
    assert value['purpose']=='showcase'


def test_werewolf_development_is_ineligible_for_formal_scoring(tmp_path):
    from adapters.benchmarks.games.werewolf.benchmark import Benchmark, DevelopmentBenchmark
    from corsi.adapters.targets.games.werewolf import WerewolfGame
    from corsi.contracts.benchmark import AdapterError

    workspace = game_workspace(tmp_path, 'werewolf', 'examples/werewolf_arena/task')
    rules = dict(mode='preview', decision_seconds=2, game_seconds=30, development_max_decisions=1)
    game = WerewolfGame()
    formal_input = dict(seed=99)
    development_input = dict(seed=99, evaluation_purpose='development')
    formal = game.run(workspace, tmp_path / 'formal', formal_input, rules)
    development = game.run(workspace, tmp_path / 'development', development_input, rules)
    assert formal['evaluation_kind'] == 'formal'
    assert development['evaluation_kind'] == 'development'
    formal_replay = json.loads((tmp_path / 'formal/replay.json').read_bytes())
    development_replay = json.loads((tmp_path / 'development/replay.json').read_bytes())
    assert formal_replay['reason'] != 'development_limit'
    assert development_replay['reason'] == 'development_limit'
    assert any(type(event['visibility']) is int for event in formal_replay['events'])
    for result in (formal, development):
        assert result['token_usage']['complete'] and result['token_usage']['call_count'] == 0
    task = SimpleNamespace(public_input=development_input)
    assert Benchmark().grade(task, dict(payload=formal), timeout=1)['scores']
    assert DevelopmentBenchmark().grade(task, dict(payload=development), timeout=1)['scores']
    with pytest.raises(AdapterError, match="formal game"):
        Benchmark().grade(task, dict(payload=development), timeout=1)
    with pytest.raises(AdapterError, match="bounded self-tests"):
        DevelopmentBenchmark().grade(task, dict(payload=formal), timeout=1)


class Benchmark(GameBenchmark):
    grader_id, runtime_id = 'example-grade', 'example-engine'
    metrics = {'team.score': dict(failure_score=0)}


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
    from adapters.benchmarks.games.kitchen.benchmark import Benchmark
    from adapters.benchmarks.games.kitchen.rules import ROLES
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
        ('corsi.adapters.targets.games.kitchen','examples/kitchen_coop/task','KitchenGame',{},[101,211,307],[1009],4),
        ('corsi.adapters.targets.games.tank','examples/tank_arena/task','TankGame',{},[101,211,307],[1009,2017,3011],12),
        ('corsi.adapters.targets.games.tetris','examples/artifact_optimization/tasks/tetris_legacy_six','TetrisGame',{},[101,211,307],[1009,2017,3011],18),
        ('corsi.adapters.targets.games.werewolf','examples/werewolf_arena/task','WerewolfGame',{'cohorts':1},[101],[1009],6),
    ]
    for module_name,source,game_name,config,valid,test,test_games in cases:
        module=importlib.import_module(module_name)
        name = {
            "KitchenGame": "kitchen",
            "TankGame": "tank",
            "TetrisGame": "tetris",
            "WerewolfGame": "werewolf",
        }[game_name]
        benchmark = resolve_type(
            dict(use=name, variant="team") if name == "kitchen" else dict(use=name)
        )
        tasks = benchmark.prepare(benchmark.resolve_config(config, base_dir=ROOT), None)["tasks"]
        assert [t['public_input']['seed'] for t in tasks if t['split']=='val']==valid, module_name
        heldout=[t for t in tasks if t['split']=='test']
        assert {t['public_input']['seed'] for t in heldout}==set(test), module_name
        assert len(heldout)==test_games and len({t['content_id'] for t in tasks})==len(tasks)
        for seed in test:
            orders = [task['public_input']['optimization_group']['order'] for task in heldout
                      if task['public_input']['seed'] == seed]
            assert orders == [orders[0][seat:] + orders[0][:seat]
                              for seat in range(len(orders))]
        with pytest.raises(ValueError, match="self-validation"):
            benchmark.resolve_config(dict(config, seed_sets=dict(train=[31], val=[17])),
                                     base_dir=ROOT)
        workspace=game_workspace(tmp_path, name, source)
        descriptor=json.loads((workspace/'context/game.json').read_bytes())
        order=[player['id'] for player in descriptor['players']]
        evidence=tmp_path/game_name
        evidence.mkdir()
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
    from corsi.adapters.targets.games.tank import TankGame
    with pytest.raises(ValueError, match='completed games'):
        TankGame().publish(dict(complete=False), tmp_path, tmp_path / 'run', 'a' * 64, 'invalid')
    assert not list(tmp_path.rglob('manifest.json'))


def test_game_target_executes_frozen_snapshot_scores_and_publishes(tmp_path):
    from adapters.benchmarks.games.tank.benchmark import Benchmark
    from corsi.adapters.targets.games.tank import Target
    from corsi.kernel.assembly import _source_snapshot
    from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore
    config = load_recipe(ROOT / "examples/tank_arena/baseline.yaml").config
    source = tmp_path / "candidate"
    shutil.copytree(Path(config["target"]["source"]) / "agents", source / "agents")
    config["target"]["source"] = str(source)
    policy = source / "agents/hunter/policy.js"
    policy.write_text(policy.read_text() + "\n// replacement for frozen snapshot test\n")
    run = tmp_path / 'run'
    store = SnapshotStore(run, FileRules(lambda path: True, 'game-contract-test'))
    snapshot = _source_snapshot(config["target"], config["scope"])
    store.save(snapshot)
    assert snapshot.files["agents/hunter/policy.js"].content == policy.read_bytes()
    assert (
        not {"context/task.json", "context/learning.py", "context/KNOWLEDGE.md"}
        & snapshot.files.keys()
    )
    context = Path(config["target"]["context"])
    assert snapshot.files["context/RULES.md"].content == (context / "RULES.md").read_bytes()
    shutil.rmtree(source)
    rules = dict(map_size=21, max_ticks=300, lives=3)
    target = Target.from_runtime(rules, dict(directory=str(run)))
    task = SimpleNamespace(task_id='tank-test', content_id='tank-test-101', split='val',
                           public_input=dict(seed=101, rules=rules))
    conflicting = SimpleNamespace(**vars(task))
    conflicting.public_input = dict(seed=101, rules=dict(rules, lives=2))
    with pytest.raises(ValueError, match="differ from frozen Benchmark"):
        target.execute(snapshot.snapshot_id, conflicting, timeout=60)
    result = target.execute(snapshot.snapshot_id, task, timeout=60)
    assert result['status'] == 'completed'
    assert result['token_usage']['call_count'] == 0
    grader = Benchmark.create(Benchmark.prepare(rules, None), None)
    scores = grader.grade(task, dict(status=result["status"], payload=result["output"]),
                          timeout=10)["scores"]
    assert scores and all(value >= 0 for value in scores.values())
    manifest = json.loads((run / result['output']['rollout']).read_bytes())
    assert manifest['complete'] and manifest['snapshot_id'] == snapshot.snapshot_id
    assert manifest['seed'] == 101 and manifest['split'] == 'val'
    assert result['output']['lifecycle']['scope_closed']


@pytest.mark.parametrize(("recipe_path", "benchmark_name"), [
    ("examples/tank_arena/baseline.yaml", "tank"),
    ("examples/tank_arena/recipe.yaml", "tank"),
    ("examples/tetris_group/recipe.yaml", "tetris"),
    ("examples/werewolf_arena/task/recipe.yaml", "werewolf"),
])
def test_official_game_recipe_loads_registered_benchmark(recipe_path, benchmark_name, tmp_path):
    config = load_recipe(ROOT / recipe_path).config
    binding = config["evaluation"]["benchmark"]
    benchmark = resolve_type(dict(use=benchmark_name))
    assert resolve_type(binding) is benchmark
    prepared = PreparationCall.prepare(
        binding, dict(directory=str(tmp_path), run_id="game", execution_id="prepare", deadline=None)
    )
    tasks = _validate_prepared(prepared, tmp_path, config)
    assert {task.split for task in tasks} == {"train", "val", "test"}
    assert isinstance(create_instance(benchmark, prepared, None), benchmark)


def test_game_context_rejects_source_shadowing_and_editable_material(tmp_path):
    from corsi.kernel.assembly import RunConflict, _source_snapshot

    config = load_recipe(ROOT / "examples/tank_arena/recipe.yaml").config
    target = config["target"]
    source = tmp_path / "source"
    target["source"] = str(source)
    (source / "context").mkdir(parents=True)
    shadow = source / "context/match.py"
    shadow.write_text("shadow")
    with pytest.raises(RunConflict, match="reserved context namespace"):
        _source_snapshot(target, config["scope"])
    shadow.unlink()
    case_material = source / "context/task.json"
    case_material.write_text("case task")
    snapshot = _source_snapshot(target, config["scope"])
    assert snapshot.files["context/task.json"].content == b"case task"
    assert "context/match.py" in snapshot.files
    formal = sorted(path for path in snapshot.files if path != "context/task.json")
    scope = dict(editable=["context/task.json"], readonly=formal, no_access=[])
    with pytest.raises(RunConflict, match="requires readonly Scope"):
        _source_snapshot(target, scope)


def test_tetris_terminal_ranking_distinguishes_winner_survivors_and_ties():
    from adapters.benchmarks.games.tetris.rules import standings

    assert standings(100, dict(winner=None, survivor=None, a=80, b=80, c=30), "winner") == {
        "winner": dict(rank=1, survival_ticks=100),
        "survivor": dict(rank=2, survival_ticks=100),
        "a": dict(rank=3.5, survival_ticks=80),
        "b": dict(rank=3.5, survival_ticks=80),
        "c": dict(rank=5, survival_ticks=30),
    }
    with pytest.raises(ValueError, match="Invalid winner"):
        standings(100, {"eliminated": 80}, "eliminated")


def test_tetris_formal_target_composes_execution_without_practice(tmp_path, monkeypatch):
    import hashlib

    from adapters.benchmarks.games.tetris.benchmark import Benchmark
    from corsi.adapters.targets.games import Game, tetris
    from corsi.contracts.benchmark import Task
    from corsi.kernel.assembly import _source_snapshot
    from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore

    config = load_recipe(ROOT / 'examples/tetris_group/recipe.yaml').config
    snapshot = _source_snapshot(config['target'], config['scope'])
    store = SnapshotStore(tmp_path, FileRules(lambda _: True, 'tetris-formal-test'))
    store.save(snapshot)
    prepared = Benchmark.prepare({}, None)
    task = Task(**next(t for t in prepared['tasks'] if t['split'] == 'val'))

    def unavailable():
        pytest.fail('Formal Target constructed the optional practice and export adapter')

    monkeypatch.setattr(tetris, 'TetrisGame', unavailable)
    target = tetris.Target.from_runtime({}, dict(directory=str(tmp_path)))
    assert not isinstance(target, Game)
    assert not hasattr(target, 'practice')
    result = target.execute(snapshot.snapshot_id, task, timeout=60)
    assert result['status'] == 'completed'
    assert result['output']['lifecycle']['scope_closed']
    scores = Benchmark.create(prepared, None).grade(
        task, dict(status=result['status'], payload=result['output']), timeout=10)
    assert 1 <= scores['scores']['expectimax.rank'] <= 6
    path = tmp_path / result['output']['rollout']
    manifest = json.loads(path.read_bytes())
    assert (
        manifest["game_id"],
        manifest["snapshot_id"],
        manifest["task_id"],
        manifest["split"],
    ) == ("tetris", snapshot.snapshot_id, task.task_id, "val")
    for name, identity in manifest['files'].items():
        assert hashlib.sha256((path.parent / name).read_bytes()).hexdigest() == identity['sha256']
