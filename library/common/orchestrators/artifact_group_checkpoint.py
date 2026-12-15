# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Artifact-group lineup state and the role histories that name screened candidates."""

from corsi.checkpoint.algorithm import BaseCheckpoint, decode_state, encode_state, history_snapshots, require_version
from corsi.checkpoint.contracts import SavedState


class ArtifactGroupCheckpoint(BaseCheckpoint):
    method = "artifact_group"
    screened_history = True

    def dump(self, state, *, index=0, baseline="baseline"):
        snapshots = [state["current"]]
        for history in state.get("role_history", {}).values():
            snapshots.extend(history_snapshots(history))
        return SavedState(encode_state(state), tuple(snapshots), ())

    def load(self, payload, version):
        require_version(version, self.state_version)
        return decode_state(payload)

    def display(self, state):
        return dict(population=None, current_version=state.get("current"))


CHECKPOINT = ArtifactGroupCheckpoint()
