# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Shared structured operators consume complete text without hiding usage failures."""

import json
from types import SimpleNamespace

import pytest

from corsi.contracts.interfaces import DiagnoseContext
from corsi.contracts.models import ScopeView
from corsi.contracts.validation import InvalidOperatorOutput
from library.common.operators._shared.structured_prompt import invoke
from library.common.operators.diagnose.structured_rca_diagnoser import StructuredRCADiagnoser
from tests.support.rollout_report import report
from tests.support.worker_receipts import ReceiptModel, complete_receipt

pytestmark = pytest.mark.unit


@pytest.mark.parametrize("shape", ["string", "content", "native"])
def test_structured_diagnosis_reads_supported_response_shapes(shape):
    finding = dict(
        observation="Train task did not meet the target",
        hypothesis="Use an explicit verification step",
        task_ids=["t0"],
        paths=["main.py"],
        components=["solver"],
        insufficient_evidence="No causal trace",
    )
    content = json.dumps(dict(summary="Investigate the implementation", findings=[finding]))
    response = {
        "string": content,
        "content": SimpleNamespace(content=content),
        "native": complete_receipt(content),
    }[shape]
    model, artifacts = ReceiptModel(response), {}
    ctx = DiagnoseContext(call_id="a", model=model, record=artifacts.__setitem__)
    result = StructuredRCADiagnoser({"solver": ["main.py"]}).diagnose(
        ScopeView("parent", {"main.py": b"code"}), report(), ctx
    )
    assert result.findings[0].hypothesis == finding["hypothesis"]
    assert result.findings[0].insufficient_evidence == "No causal trace"
    effective, = [
        value["messages"] for key, value in artifacts.items()
        if key.startswith("diagnosis-effective-input-")
    ]
    original = artifacts["diagnosis-input"]["messages"]
    assert effective == model.calls[0]["messages"]
    assert effective[0]["content"].startswith(original[0]["content"])
    assert "Exact final diagnosis contract" in effective[0]["content"]
    assert effective[1] == original[1]
    if shape == "native":
        assert artifacts["diagnosis-response"] == response
    else:
        assert artifacts["diagnosis-response"]["content"] == content


@pytest.mark.parametrize(
    "fault",
    [
        "incomplete",
        "error",
        "missing_usage",
        "invalid_usage",
        "missing_output",
        "nontext_output",
        "truncated",
    ],
)
def test_invalid_response_never_becomes_a_successful_diagnosis(fault):
    content = '{"summary":"looks valid","findings":[]}'
    response = complete_receipt(content)
    if fault == "incomplete":
        response["agent_usage"]["complete"] = False
    elif fault == "error":
        response["error"] = "native task failed"
    elif fault == "missing_usage":
        response.pop("agent_usage")
    elif fault == "invalid_usage":
        response["agent_usage"] = None
    elif fault == "missing_output":
        response.pop("output")
    elif fault == "nontext_output":
        response["output"] = {"summary": "looks valid", "findings": []}
    else:
        response = SimpleNamespace(content=content, finish_reason="length")
    artifacts = {}
    ctx = DiagnoseContext(call_id="a", model=ReceiptModel(response), record=artifacts.__setitem__)
    with pytest.raises(InvalidOperatorOutput):
        invoke(ctx, "diagnosis", "fixture", {})
    assert "diagnosis-response" in artifacts
    if isinstance(response, dict):
        assert artifacts.get("diagnosis-response") == response


def test_provider_failure_preserves_error_and_original_exception():
    failure = RuntimeError("local injected failure")
    artifacts = {}
    ctx = DiagnoseContext(call_id="a", model=ReceiptModel(failure), record=artifacts.__setitem__)
    with pytest.raises(RuntimeError, match="local injected failure") as caught:
        invoke(ctx, "diagnosis", "fixture", {})
    assert caught.value is failure
    error = artifacts.get("diagnosis-error")
    assert isinstance(error, dict), "Missing diagnosis-error record"
    assert error.get("kind") == "RuntimeError"
