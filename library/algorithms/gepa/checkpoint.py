# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""GEPA population state and the candidates that still need validation scores."""

from corsi.checkpoint.algorithm import BaseCheckpoint, decode_state, encode_state, require_version
from corsi.checkpoint.contracts import ImportPlan, SavedState


class PopulationCheckpoint(BaseCheckpoint):
    method = "population"
    attach_without_nodes = True

    def dump(self, state, *, index=0, baseline="baseline"):
        return SavedState(encode_state(state), tuple(state["versions"]), ())

    def load(self, payload, version):
        require_version(version, self.state_version)
        return decode_state(payload)

    def plan_import(self, state, context):
        pending = tuple(
            sid for sid in dict.fromkeys(state["versions"]) if sid not in context.valid_validation_scores
        )
        return ImportPlan(reevaluate=pending)


CHECKPOINT = PopulationCheckpoint()
