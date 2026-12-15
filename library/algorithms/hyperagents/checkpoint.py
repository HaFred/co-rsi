# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""HyperAgents keeps every evaluation named by the archive."""

from corsi.checkpoint.algorithm import BaseCheckpoint, decode_state, encode_state, require_version
from corsi.checkpoint.contracts import ImportPlan, IncompatibleCheckpoint, SavedState


class HyperagentsCheckpoint(BaseCheckpoint):
    method = "hyperagents"

    def dump(self, state, *, index=0, baseline="baseline"):
        snapshots = [node["snapshot_id"] for node in state["archive"]]
        evaluations = []
        for node in state["archive"]:
            evaluations.extend(node.get("eval_ids", ()))
        return SavedState(encode_state(state), tuple(snapshots), tuple(evaluations))

    def load(self, payload, version):
        require_version(version, self.state_version)
        return decode_state(payload)

    def plan_import(self, state, context):
        if context.scoring_context_changed:
            raise IncompatibleCheckpoint(
                "hyperagents checkpoint includes scoring-dependent state. "
                "Choose a candidate point to change evaluation conditions."
            )
        return ImportPlan()

    def display(self, state):
        return dict(
            population=[node["snapshot_id"] for node in state.get("archive", ())],
            current_version=None,
        )


CHECKPOINT = HyperagentsCheckpoint()
