"""Supervisor-only frozen opponents; the requesting player sees only its own trace."""

import asyncio
import hashlib
import json
import os
from pathlib import Path
import stat
import tempfile
import uuid


class GamePracticeService:
    roles = ()
    policy_name = "policy.js"
    max_ticks = 1200
    min_seed = 0
    policy_path = None
    heldout_seeds = (101, 211, 307, 1009)

    def __init__(self, workspace, state, candidate, ctx, config, *, timeout, max_bytes, uid):
        self.workspace, self.state, self.ctx, self.uid = workspace, state, ctx, uid
        self.role = ctx.config["agent_id"]
        forbidden_seeds = json.loads(ctx.config.get("forbidden_practice_seeds", "[]"))
        self.heldout_seeds = tuple(sorted(set(self.heldout_seeds) | set(forbidden_seeds)))
        self.files = candidate.supervisor_files if hasattr(candidate, 'supervisor_files') else {
            p: candidate.read_bytes(p) for p in candidate.list_paths()}
        self.sources = {r: self.files[self.policy_path or f"agents/{r}/{self.policy_name}"].decode()
                        for r in self.roles}
        self.mailbox = state / "probe"
        self.mailbox.mkdir(mode=0o700)
        self.mailbox_fd = None
        if os.name == 'posix':
            self.mailbox_fd = os.open(
                self.mailbox, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC | os.O_NOFOLLOW, mode=0o700)
        self.calls = 0
        self.maximum = config.get("max_calls", 32)
        self.history = Path(config["history_directory"]) / "practice"
        self.history.mkdir(parents=True, exist_ok=True, mode=0o700)

    def instructions(self):
        from .benchmark import GameBenchmark
        training_seed = GameBenchmark.training_seed(self.ctx.config.get('group_round', 0))
        while training_seed in self.heldout_seeds:
            training_seed += 1000000
        return (f"Private practice API: python context/probe.py --output <your-directory> --seed <training-seed>. "
                f"Suggested exploration seed this round: {training_seed}; "
                f"fixed public self-validation seed: {GameBenchmark.self_validation_seed}. "
                f"At most {self.maximum} games per round. Opponents are frozen on the supervisor side. "
                "Only your own observations, actions and outcome are returned. "
                "No opponent source, full replay or other player's log is accessible. "
                "Inspect context/game.json and context/GAME_API.md for the shared testing contract. "
                f"Do not use Validation/Test seeds {self.heldout_seeds}.")

    @staticmethod
    def trusted_directories():
        return ()

    def __call__(self, execution_directory):
        # Pin the original directory: an Agent cannot redirect a root reader
        # or writer by replacing its writable mailbox with a symlink.
        if self.mailbox_fd is None:
            raise RuntimeError('Private practice requires Linux directory capabilities')
        names = sorted(n for n in os.listdir(self.mailbox_fd) if n.endswith('.request.json'))[:64]
        for name in names:
            response = name.replace('.request.json', '.response.json')
            try:
                os.stat(response, dir_fd=self.mailbox_fd, follow_symlinks=False)
                continue
            except FileNotFoundError:
                pass
            self.calls += 1
            try:
                if self.calls > self.maximum:
                    raise ValueError("private_practice_budget_or_request")
                descriptor = os.open(name, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=self.mailbox_fd)
                with os.fdopen(descriptor, 'rb') as stream:
                    info = os.fstat(stream.fileno())
                    wrong_owner = self.uid is not None and info.st_uid != self.uid
                    if not stat.S_ISREG(info.st_mode) or info.st_size > 1024 * 1024 or wrong_owner:
                        raise ValueError('Untrusted private practice request')
                    request = json.loads(stream.read(1024 * 1024 + 1))
                if set(request) != {"source", "seed", "seat", "max_ticks"}:
                    raise ValueError("Unsupported private practice request")
                valid_seed = (type(request["seed"]) is int
                              and self.min_seed <= request["seed"] < 2**32
                              and request["seed"] not in self.heldout_seeds)
                valid_seat = type(request["seat"]) is int and 0 <= request["seat"] < len(self.roles)
                valid_ticks = (type(request["max_ticks"]) is int
                               and 300 <= request["max_ticks"] <= self.max_ticks)
                valid_request = isinstance(request["source"], str) and valid_seed and valid_seat and valid_ticks
                if not valid_request:
                    raise ValueError("Invalid private practice parameters")
                value = self.query(request)
            except (ValueError, OSError, RuntimeError, KeyError):
                value = dict(complete=False, error="private_practice_unavailable_or_invalid")
            self.ctx.record(f"private-practice-{self.calls}", dict(role=self.role, complete=value.get("complete")))
            canonical = self.history / f"{self.ctx.call_id.replace(':', '_')}-{self.calls}.json"
            canonical.write_text(json.dumps(value))
            temporary = uuid.uuid4().hex + '.response.tmp'
            descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                                 0o600, dir_fd=self.mailbox_fd)
            with os.fdopen(descriptor, 'w') as stream:
                json.dump(value, stream)
                if self.uid is not None:
                    os.fchown(stream.fileno(), self.uid, self.uid)
            os.rename(temporary, response, src_dir_fd=self.mailbox_fd, dst_dir_fd=self.mailbox_fd)

    def __del__(self):
        descriptor = getattr(self, 'mailbox_fd', None)
        if descriptor is not None:
            os.close(descriptor)
            self.mailbox_fd = None

    def query(self, request):
        order = [r for r in self.roles if r != self.role]
        order.insert(request['seat'], self.role)
        with tempfile.TemporaryDirectory(prefix='game-private-opponents-') as temporary:
            root = Path(temporary)
            workspace, output = root / 'workspace', root / 'output'
            for name, data in self.files.items():
                path = workspace / name
                if not path.resolve().is_relative_to(workspace.resolve()):
                    raise ValueError('Invalid task path')
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
            policy = workspace / (self.policy_path or f'agents/{self.role}/{self.policy_name}')
            policy.write_text(request['source'], encoding='utf-8')
            return self.game_type().practice(workspace, output, request['source'], self.role,
                request['seed'], order, request['max_ticks'])
