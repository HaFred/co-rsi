"""Private role views never expose opponent sources or cross-role attempt feedback."""

from pathlib import Path
from types import SimpleNamespace
import os

import pytest

from library.common.operators.optimize.private_artifact import PrivateView


class Candidate:
    parent_id = "parent"

    def access(self, path):
        return "readonly" if path.startswith("context/") else "editable"


def test_production_recipe_uses_fresh_private_workers_and_role_history():
    import yaml
    case = Path(__file__).resolve().parents[2] / 'examples/tank_arena'
    recipe = yaml.safe_load((case / 'recipe.yaml').read_text())
    assert recipe['orchestrator']['config']['persistent_sessions'] is False
    optimize = recipe['orchestrator']['operators']['optimize']
    assert optimize['name'] == 'PrivateArtifactAgent'
    assert optimize['config']['session_service']['name'] == 'PracticeService'
    assert 'session' not in optimize['config']
    assert optimize['config']['uid_base'] >= 20000
    manifest = yaml.safe_load((case / 'rsi-lab-artifact.yaml').read_text(encoding='utf-8'))
    assert 'orchestrator.operators.optimize.config.history_directory' in manifest['run_paths']


def test_private_view_omits_opponents_and_preserves_supervisor_lineup():
    files = {"context/RULES.md": b"public rules", "agents/hunter/policy.js": b"my policy",
             "agents/collector/policy.js": b"opponent secret", "agents/collector/training.json": b"opponent trace"}
    view = PrivateView(Candidate(), files, dict(id="hunter", editable=["agents/hunter/**"]))
    assert set(view.list_paths()) == {"context/RULES.md", "agents/hunter/policy.js"}
    for name in ("agents/collector/policy.js", "agents/collector/training.json"):
        assert view.access(name) == "noaccess"
        with pytest.raises(PermissionError):
            view.read_bytes(name)
        with pytest.raises(ValueError):
            view.write_bytes(name, b"tampered")
    view.write_bytes("agents/hunter/weights.json", b"trained weights")
    assert files["agents/collector/policy.js"] == b"opponent secret"
    assert view.supervisor_files is files


@pytest.mark.skipif(os.name != 'posix', reason='Directory-capability mailbox requires Linux')
def test_practice_service_holds_opponents_outside_player_workspace(tmp_path):
    from examples.tank_arena.practice_service import PracticeService, ROLES
    workspace, state = tmp_path / "workspace", tmp_path / "state"
    workspace.mkdir()
    state.mkdir()
    candidate = SimpleNamespace(supervisor_files={f"agents/{r}/policy.js": f"secret-{r}".encode() for r in ROLES})
    ctx = SimpleNamespace(config=dict(agent_id="collector", forbidden_practice_seeds="[401, 503]"),
                          call_id="round-0", record=lambda *args: None)
    service = PracticeService(workspace, state, candidate, ctx,
                              dict(history_directory=str(tmp_path / "supervisor-history")),
                              timeout=30, max_bytes=1024, uid=None)
    assert service.sources["hunter"] == "secret-hunter"
    assert not list(workspace.rglob("policy.js"))
    assert "Only your own" in service.instructions()
    assert {401, 503} <= set(service.heldout_seeds)
    # Private API rejects arbitrary path/command fields and held-out seeds.
    import json
    for request in (dict(command="cat /opponent/policy.js"),
                    dict(source="function act(){return {}}", seed=101, seat=0, max_ticks=300)):
        path = service.mailbox / "test.request.json"
        response = service.mailbox / "test.response.json"
        response.unlink(missing_ok=True)
        path.write_text(json.dumps(request))
        service(None)
        assert not json.loads(response.read_text())["complete"]


def test_failed_worker_delivery_still_archives_own_source_and_log(tmp_path):
    import json
    from library.common.operators.optimize.private_artifact import PrivateArtifactAgent
    operator = PrivateArtifactAgent.__new__(PrivateArtifactAgent)
    operator.config = dict(max_product_bytes=1024)
    operator.role = dict(id='hunter', editable=['agents/hunter/**'])
    operator.feedback = None
    operator.role_history = tmp_path / 'canonical'
    workspace, state = tmp_path / 'workspace', tmp_path / 'state'
    (workspace / 'agents/hunter').mkdir(parents=True)
    (workspace / 'agents/hunter/policy.js').write_text('failed draft')
    state.mkdir()
    log = state / 'agent.log'
    log.write_text('actual failed attempt')
    result = dict(status='completed', value=dict(code=1))
    operator.record_delivery(None, {}, workspace, state, log, result, SimpleNamespace(call_id='round-0'))
    attempt = operator.role_history / 'round-0'
    assert (attempt / 'source/agents/hunter/policy.js').read_text() == 'failed draft'
    assert (attempt / 'agent.log').read_text() == 'actual failed attempt'
    assert json.loads((attempt / 'delivery-status.json').read_text()) == result


@pytest.mark.skipif(os.name != 'posix', reason='Linux private mailbox capability')
def test_private_mailbox_cannot_be_redirected_to_another_role(tmp_path):
    import json
    from examples.tank_arena.practice_service import PracticeService, ROLES
    workspace, state = tmp_path / 'workspace', tmp_path / 'state'
    workspace.mkdir()
    state.mkdir()
    candidate = SimpleNamespace(supervisor_files={f'agents/{r}/policy.js': b'parent' for r in ROLES})
    ctx = SimpleNamespace(config=dict(agent_id='hunter'), call_id='attack-test', record=lambda *a: None)
    service = PracticeService(workspace, state, candidate, ctx,
        dict(history_directory=str(tmp_path / 'trusted-history')), timeout=30, max_bytes=1024, uid=None)
    victim = tmp_path / 'another-role'
    victim.mkdir()
    secret = victim / 'foreign.request.json'
    secret.write_text(json.dumps(dict(source='OPPONENT_SECRET', seed=17, seat=0, max_ticks=300)))
    original = state / 'original-mailbox'
    service.mailbox.rename(original)
    service.mailbox.symlink_to(victim, target_is_directory=True)
    service(None)
    assert not (victim / 'foreign.response.json').exists()
    assert not list(service.history.glob('*.json'))
    (original / 'linked.request.json').symlink_to(secret)
    service(None)
    response = json.loads((original / 'linked.response.json').read_text())
    assert not response['complete']
    assert 'OPPONENT_SECRET' not in json.dumps(response)


@pytest.mark.skipif(os.name != 'posix', reason='Linux worker evidence isolation')
def test_archiver_does_not_follow_agent_evidence_symlinks(tmp_path):
    from library.common.operators.optimize.private_artifact import PrivateArtifactAgent
    operator = PrivateArtifactAgent.__new__(PrivateArtifactAgent)
    operator.config = dict(max_product_bytes=1024)
    operator.role = dict(id='hunter', editable=['agents/hunter/**'])
    operator.feedback = None
    operator.role_history = tmp_path / 'canonical'
    workspace, state = tmp_path / 'workspace', tmp_path / 'state'
    (workspace / 'agents/hunter').mkdir(parents=True)
    (workspace / 'agents/hunter/policy.js').write_text('own draft')
    state.mkdir()
    victim = tmp_path / 'foreign'
    victim.mkdir()
    (victim / 'history.jsonl').write_text('OPPONENT_SECRET')
    for name in ('TASK.md', 'agent.log', 'fresh-receipt.json'):
        (state / name).symlink_to(victim / 'history.jsonl')
    (state / 'fresh-conversation').symlink_to(victim, target_is_directory=True)
    operator.record_delivery(None, {}, workspace, state, state / 'agent.log', {},
                             SimpleNamespace(call_id='symlink-attempt'))
    assert all('OPPONENT_SECRET' not in p.read_text() for p in operator.role_history.rglob('*') if p.is_file())


@pytest.mark.skipif(os.name != 'posix', reason='Linux worker state writes')
def test_privileged_state_write_replaces_symlink_without_touching_victim(tmp_path):
    from corsi.adapters.workers.isolated.cli import write_state
    state = tmp_path / 'state'
    state.mkdir()
    victim = tmp_path / 'foreign'
    victim.write_text('foreign history')
    target = state / 'resource-cleanup.json'
    target.symlink_to(victim)
    write_state(state, target.name, 'own receipt')
    assert victim.read_text() == 'foreign history'
    assert not target.is_symlink()
    assert target.read_text() == 'own receipt'


@pytest.mark.skipif(os.name != 'posix', reason='Linux Landlock boundary')
def test_landlock_private_worker_cannot_read_opponent_tree(tmp_path):
    import subprocess
    import sys
    own, opponent = tmp_path / 'own', tmp_path / 'opponent'
    own.mkdir()
    opponent.mkdir()
    (own / 'policy').write_text('own')
    (opponent / 'policy').write_text('opponent')
    program = """
from pathlib import Path
from corsi.adapters.workers.isolated.landlock import restrict
import sys
own, opponent = map(Path, sys.argv[1:])
restrict(['/usr', '/lib', '/lib64', own], [own])
assert (own / 'policy').read_text() == 'own'
try:
    (opponent / 'policy').read_text()
except PermissionError:
    pass
else:
    raise AssertionError('opponent source visible')
(own / 'delivery').write_text('updated')
"""
    subprocess.run([sys.executable, '-c', program, str(own), str(opponent)], check=True)
    assert (own / 'delivery').read_text() == 'updated'
