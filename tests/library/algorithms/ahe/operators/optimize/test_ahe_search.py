# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import json
from types import SimpleNamespace

import pytest

from library.algorithms.ahe.operators.gate.ahe_attribution_gate import verdicts
from library.algorithms.ahe.operators.optimize.ahe_agentic_mutator import ManifestError, parse_manifest

pytestmark = pytest.mark.unit


def test_manifest_and_effects_match_categorical_flashrsi_semantics():
    value = dict(
        failure_evidence=[],
        root_cause="cause",
        targeted_fix="fix",
        predicted_impact=dict(fix_tasks=["a", "b"], risk_tasks=["c"]),
        changes=[
            dict(path="solver.py", fix_tasks=None),
            dict(path="new.py", fix_tasks=[], risk_tasks=[]),
        ],
    )
    manifest = parse_manifest(
        "<MANIFEST>" + json.dumps(value) + "</MANIFEST>"
    )
    assert manifest["changes"][1]["predicted_fix_tasks"] == []
    report = verdicts(manifest, dict(a=0, b=0.3, c=1, d=1), dict(a=1, b=0.8, c=0, d=0))
    assert report["changes"][0]["verdict"] == "MIXED"
    assert report["changes"][0]["still_failed"] == ["b"]
    assert report["unattributed_regressions"] == ["d"]
    assert parse_manifest(json.dumps(dict(value, changes=[])))["changes"] == []
    with pytest.raises(ManifestError, match="valid JSON"):
        parse_manifest("invalid")


def test_delivery_preserves_changes_to_existing_runtime_files(tmp_path):
    from library.algorithms.ahe.operators.optimize.ahe_agentic_mutator import AHEAgenticMutator

    mutator = AHEAgenticMutator.__new__(AHEAgenticMutator)
    mutator.config = dict(max_log_bytes=10000)
    before = {"logs/owned.log": b"original"}
    after = {"logs/owned.log": b"changed", "logs/generated.log": b"new"}
    manifest = dict(
        failure_evidence=[],
        root_cause="cause",
        targeted_fix="fix",
        changes=[dict(path="logs/owned.log")],
    )
    (tmp_path / "last-message.txt").write_text(json.dumps(manifest))
    records = {}
    ctx = SimpleNamespace(record=lambda key, value: records.update({key: value}))
    candidate = SimpleNamespace(access=lambda path: "editable")
    assert mutator.prepare_delivery(candidate, before, after, tmp_path, tmp_path / "log", ctx) == {
        "logs/owned.log": b"changed"
    }
    recorded_manifest = records.get("ahe-manifest")
    assert isinstance(recorded_manifest, dict), "Missing ahe-manifest record"
    changes = recorded_manifest.get("changes")
    assert isinstance(changes, list) and changes
    assert changes[0].get("path") == "logs/owned.log"
