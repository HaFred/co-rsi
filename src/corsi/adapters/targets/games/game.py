"""A game owns physics; this adapter owns bounded execution and replay identity."""

from abc import ABC, abstractmethod
import asyncio
import hashlib
import json
import os
from pathlib import Path
import time
import uuid

from corsi.substrate.process.supervision import ProcessRun
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore


class Game(ABC):
    """Implement prepare/finish for a game, retaining its own rules and scoring.

    prepare returns (argv, JSON request). finish validates terminal identity and
    returns the task output. Engine failure or unconfirmed cleanup raises.
    """

    game_id = None
    execution_timeout = 180
    output_limit = 32 * 1024 * 1024

    def execution_environment(self):
        """Default policies have no model credentials or host runtime access."""
        return {k: v for k, v in os.environ.items()
                if k in ('PATH', 'SystemRoot', 'TEMP', 'TMP', 'HOME', 'LANG')}

    def working_directory(self, workspace, evidence):
        return evidence

    def requires_managed_model_calls(self, rules):
        return False

    @staticmethod
    def world_seed(public_input):
        """World seeds belong to the task, independently of group seat plans."""
        seed = public_input.get('seed', 17)
        if type(seed) is not int or not 0 <= seed < 2**32:
            raise ValueError('Game seed must be an unsigned 32-bit integer')
        return seed

    def describe(self, workspace):
        """Return the immutable, agent-visible observation/action specification."""
        value = json.loads((workspace / 'context/game.json').read_bytes())
        if value.get('protocol') != 'corsi-game/1' or value.get('game_id') != self.game_id:
            raise ValueError('Game interface identity mismatch')
        return value

    @staticmethod
    def player_labels(workspace, descriptor):
        """Optional algorithm names travel with the accepted player snapshot."""
        labels = {}
        for player in descriptor['players']:
            path = (workspace / player['policy']).parent / 'metadata.json'
            if not path.resolve().is_relative_to(workspace.resolve()):
                continue
            try:
                metadata = json.loads(path.read_bytes())
                name = metadata.get('display_name') if isinstance(metadata, dict) else None
                if isinstance(name, str) and 0 < len(name.strip()) <= 80 and all(ord(c) >= 32 for c in name):
                    labels[player['id']] = name.strip()
            except (ValueError, OSError):
                continue  # Presentation metadata never changes formal scoring.
        return labels

    @abstractmethod
    def prepare(self, workspace, evidence, public_input, rules):
        raise NotImplementedError

    @abstractmethod
    def finish(self, raw, request, evidence):
        raise NotImplementedError

    @abstractmethod
    def practice(self, workspace, evidence, source, role, seed, order, ticks):
        """Return this role's observations/actions/outcome, excluding spectator data."""
        raise NotImplementedError

    def viewer(self):
        return Path(__file__).with_name('viewer.html').read_text(encoding='utf-8')

    def run(self, workspace, evidence, public_input, rules, *, timeout=None, policy_override=None):
        descriptor = self.describe(workspace)
        evidence.mkdir(parents=True, exist_ok=True)
        command, request = self.prepare(workspace, evidence, public_input, rules)
        if policy_override:
            if set(policy_override) - {p['id'] for p in request['roster']}:
                raise ValueError('Practice override must name a declared player')
            for player in request['roster']:
                player['source'] = policy_override.get(player['id'], player['source'])
        run = ProcessRun()
        stdout, stderr = asyncio.run(run.execute(command, json.dumps(request).encode(),
            cwd=self.working_directory(workspace, evidence), env=self.execution_environment(),
            timeout=self.execution_timeout if timeout is None else min(timeout, self.execution_timeout),
            output_limit=self.output_limit, fail_on_output_limit=True))
        (evidence / 'stderr.txt').write_bytes(stderr)
        if run.process.returncode or not run.state.get('scope_closed'):
            reason = stderr.decode(errors='replace')[-1500:]
            raise RuntimeError('Game execution failed or cleanup unconfirmed: ' + reason)
        output = self.finish(json.loads(stdout), request, evidence)
        output.update(game_id=self.game_id, schema_version=1, lifecycle=run.state)
        output['player_labels'] = self.player_labels(workspace, descriptor)
        return output

    def publish(self, output, evidence, directory, snapshot, task_id, *, split=None, purpose=None):
        """Publish immutable replay files only after engine validation and shutdown."""
        if output.get('complete') is not True or not output.get('lifecycle', {}).get('scope_closed'):
            raise ValueError('Only completed games with confirmed cleanup can be published')
        replay = json.loads((evidence / 'replay.json').read_bytes())
        if output.get('player_labels'):
            replay['player_labels'] = dict(output['player_labels'])
        html = self.viewer().replace('__REPLAY_DATA__', json.dumps(replay).replace('<', '\\u003c'))
        destination = directory / 'game-rollouts' / snapshot / evidence.name
        destination.mkdir(parents=True)
        payload = {'replay.json': json.dumps(replay).encode(), 'replay.html': html.encode()}
        for name, data in payload.items():
            (destination / name).write_bytes(data)
        manifest = dict(schema_version=1, game_id=self.game_id, snapshot_id=snapshot, task_id=task_id,
            split=split, purpose=purpose,
            seed=replay.get('seed', replay.get('record', {}).get('seed')), complete=True,
            files={name: dict(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data))
                   for name, data in payload.items()})
        # Readers treat the manifest as the commit marker; partial exports stay invisible.
        (destination / 'manifest.json').write_text(json.dumps(manifest), encoding='utf-8')
        return str(destination.relative_to(directory) / 'manifest.json')


class GameTarget:
    retry_safe = True
    metering = 'external'
    execution_timeout = 180
    game_type = None

    def __init__(self, config=None, directory=None):
        self.config = dict(config or {})
        self.directory = directory

    @classmethod
    def from_runtime(cls, config, runtime):
        return cls(config, Path(runtime['directory']))

    def execute(self, snapshot_id, task, *, timeout):
        started = time.monotonic()
        started_at = time.time()
        game = self.game_type()
        key = hashlib.sha256((snapshot_id + task.content_id).encode()).hexdigest()[:24]
        evidence = self.directory / 'task-evidence' / (key + '-' + uuid.uuid4().hex[:12])
        store = SnapshotStore(self.directory, FileRules(lambda _: True, 'game-task'), create=False)
        with store.materialize(store.load(snapshot_id)) as workspace:
            output = game.run(workspace, evidence, task.public_input, self.config, timeout=timeout)
        (evidence / 'summary.json').write_text(json.dumps(dict(snapshot=snapshot_id,
            plan=task.public_input.get('optimization_group'), result=output, lifecycle=output['lifecycle'],
            started_at=started_at, admitted_at=output.get('admitted_at', started_at),
            finished_at=time.time())), encoding='utf-8')
        if output.get('invalid'):
            return dict(status='failed', output=output, elapsed=time.monotonic() - started)
        output['rollout'] = game.publish(output, evidence, self.directory, snapshot_id, task.task_id,
            split=task.split, purpose=task.public_input.get('evaluation_purpose', 'evaluation'))
        token_usage = output.get('token_usage') or dict(usage=dict(input_tokens=0, output_tokens=0),
            complete=True, call_count=0, granularity='aggregate')
        return dict(status='completed', output=output, elapsed=time.monotonic() - started,
                    token_usage=token_usage)
