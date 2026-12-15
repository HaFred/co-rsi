# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Evo-Harness keeps the current skill snapshot and the validation report of the best one."""

from corsi.checkpoint.algorithm import BaseCheckpoint, decode_state, encode_state, require_version
from corsi.checkpoint.contracts import ImportPlan, IncompatibleCheckpoint, SavedState


class EvoHarnessCheckpoint(BaseCheckpoint):
    method = "evo_harness"

    def dump(self, state, *, index=0, baseline="baseline"):
        snapshots = [state["current"], state["best"]]
        if state.get("validated"):
            snapshots.append(state["validated"])
        evaluations = []
        if state.get("best_validation") is not None:
            evaluations.append(state["best_validation"])
        return SavedState(encode_state(state), tuple(snapshots), tuple(evaluations))

    def load(self, payload, version):
        require_version(version, self.state_version)
        return decode_state(payload)

    def plan_import(self, state, context):
        if context.scoring_context_changed:
            raise IncompatibleCheckpoint(
                "evo_harness checkpoint includes scoring-dependent state. "
                "Choose a candidate point to change evaluation conditions."
            )
        return ImportPlan()

    def display(self, state):
        return dict(population=None, current_version=state.get("current"))


CHECKPOINT = EvoHarnessCheckpoint()
