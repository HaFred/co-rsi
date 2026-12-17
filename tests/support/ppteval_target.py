"""Replay an already generated PPTX to verify formal evaluation/recovery."""

import hashlib
from pathlib import Path

from corsi.substrate.configuration import fields


class PPTReplayTarget:
    metering = "none"
    no_model = True
    retry_safe = True
    execution_timeout = 10

    @classmethod
    def normalize_config(cls, c, *, base_dir):
        v = fields(c, {}, required=("candidate",))
        v["candidate"] = str((Path(base_dir) / v["candidate"]).resolve())
        return v

    @classmethod
    def from_runtime(cls, c, runtime):
        return cls(c, runtime)

    def __init__(self, c, runtime):
        self.config, self.runtime = c, runtime

    def execute(self, snapshot_id, task, *, timeout):
        raw = Path(self.config["candidate"]).read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        path = "target-outputs/ppt-replay/" + sha + ".pptx"
        p = Path(self.runtime["directory"]) / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(raw)
        ref = dict(path=path, sha256=sha)
        return dict(
            status="completed", output=None, answer="", elapsed=0.01, artifacts=[ref], result_artifacts={"pptx": ref}
        )
