# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Multi-candidate search state shared with the default candidate pool."""

from corsi.checkpoint.algorithm import BaseCheckpoint, decode_state, encode_state, require_version
from corsi.checkpoint.contracts import ImportPlan, SavedState
from corsi.contracts.models import screened_versions


class MultiCandidateCheckpoint(BaseCheckpoint):
    method = "multi_candidate"
    readable_from = frozenset({"default", "multi_candidate"})
    screened_history = True
    attach_without_nodes = True

    def dump(self, state, *, index=0, baseline="baseline"):
        snapshots = list(state["versions"])
        snapshots.extend(screened_versions(state.get("history", ())))
        return SavedState(encode_state(state), tuple(snapshots), ())

    def load(self, payload, version):
        require_version(version, self.state_version)
        return decode_state(payload)

    def plan_import(self, state, context):
        pending = tuple(
            sid for sid in dict.fromkeys(state["versions"]) if sid not in context.valid_validation_scores
        )
        return ImportPlan(reevaluate=pending)


CHECKPOINT = MultiCandidateCheckpoint()
