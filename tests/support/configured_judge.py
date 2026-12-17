"""Offline execution output for the configured-judge real-process integration test."""

from corsi.substrate.configuration import fields
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore


class TextTarget:
    retry_safe = True
    metering = "none"
    no_model = True
    execution_timeout = 10

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        return fields(config, {})

    @classmethod
    def from_runtime(cls, config, runtime):
        return cls(runtime["directory"])

    def __init__(self, directory):
        self.directory = directory

    def execute(self, snapshot_id, task, *, timeout):
        files = (
            SnapshotStore(self.directory, FileRules(lambda _: True, "configured-test"), create=False)
            .load(snapshot_id)
            .files
        )
        improved = b"optimized" in files["solver.py"].content
        return dict(
            status="completed", output=None, answer="required explanation" if improved else "required", elapsed=0.01
        )
