# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""OPRO carries its ordered Train reports and the Scope they were scored under."""

from corsi.checkpoint.algorithm import BaseCheckpoint, decode_state, encode_state, require_version
from corsi.checkpoint.contracts import ImportPlan, IncompatibleCheckpoint, SavedState


class OproCheckpoint(BaseCheckpoint):
    method = "opro"
    lineage = "query"

    def dump(self, state, *, index=0, baseline="baseline"):
        evaluations = tuple(state["evaluations"])
        return SavedState(encode_state(state), tuple(state.get("versions") or ()), evaluations)

    def load(self, payload, version):
        require_version(version, self.state_version)
        return decode_state(payload)

    def plan_import(self, state, context):
        if context.target_config["scope"] != context.source_config["scope"]:
            raise IncompatibleCheckpoint(
                "OPRO checkpoint requires its original Scope. Select a candidate to start a new search."
            )
        if context.scoring_context_changed:
            raise IncompatibleCheckpoint(
                "opro checkpoint includes scoring-dependent state. "
                "Choose a candidate point to change evaluation conditions."
            )
        return ImportPlan()


CHECKPOINT = OproCheckpoint()
