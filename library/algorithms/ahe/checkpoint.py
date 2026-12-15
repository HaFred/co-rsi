# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""AHE keeps the reference report used for attribution."""

from corsi.checkpoint.algorithm import BaseCheckpoint, decode_state, encode_state, require_version
from corsi.checkpoint.contracts import ImportPlan, IncompatibleCheckpoint, SavedState


class AheCheckpoint(BaseCheckpoint):
    method = "ahe"

    def dump(self, state, *, index=0, baseline="baseline"):
        snapshots = [state["current"], state["best"], *state.get("comparison_versions", ())]
        return SavedState(encode_state(state), tuple(snapshots), (state["report"],))

    def load(self, payload, version):
        require_version(version, self.state_version)
        return decode_state(payload)

    def plan_import(self, state, context):
        if context.scoring_context_changed:
            raise IncompatibleCheckpoint(
                "ahe checkpoint includes scoring-dependent state. "
                "Choose a candidate point to change evaluation conditions."
            )
        return ImportPlan()

    def display(self, state):
        return dict(population=state.get("comparison_versions"), current_version=state.get("current"))


CHECKPOINT = AheCheckpoint()
