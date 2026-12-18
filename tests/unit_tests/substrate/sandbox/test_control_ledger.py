# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Unit tests for SQLite WAL ExecutionLedger state machine, tombstones, and reconciliation."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from corsi.substrate.sandbox.backends.protocol import ExecutionRecord, ExecutionState
from corsi.substrate.sandbox.client import SandboxError
from corsi.substrate.sandbox.control.ledger import ExecutionLedger
from corsi.substrate.sandbox.egress.metering import MeteringReceipt

pytestmark = pytest.mark.unit


def _make_record(
    run_id: str = "run-1",
    execution_id: str = "exec-1",
    digest: str = "digest-a",
    deadline_at: float = 2000.0,
    state: ExecutionState = ExecutionState.PENDING_CREATE,
) -> ExecutionRecord:
    return ExecutionRecord(
        run_id=run_id,
        execution_id=execution_id,
        role="candidate",
        request_digest=digest,
        deadline_at=deadline_at,
        state=state,
        backend_type="docker_runc",
        isolation_level="runc",
    )


def test_ledger_uses_wal_and_idempotent_register_intent(tmp_path: Path) -> None:
    db_path = tmp_path / "ledger.sqlite3"
    ledger = ExecutionLedger(db_path)
    try:
        conn = sqlite3.connect(str(db_path))
        mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
        conn.close()
        assert str(mode).lower() == "wal"

        rec1 = _make_record()
        stored = ledger.register_intent(rec1)
        assert stored.state == ExecutionState.PENDING_CREATE

        # Same request_digest is idempotent.
        replay = ledger.register_intent(_make_record())
        assert replay.request_digest == "digest-a"

        # Conflicting request_digest is rejected.
        with pytest.raises(ValueError, match="Conflicting"):
            ledger.register_intent(_make_record(digest="digest-b"))
    finally:
        ledger.close()


def test_ledger_tombstone_blocks_late_create_and_reconciles_expired(tmp_path: Path) -> None:
    ledger = ExecutionLedger(tmp_path / "ledger.sqlite3")
    try:
        tomb = ledger.mark_tombstone("run-1", "exec-cancelled", deadline_at=100.0)
        assert tomb.state == ExecutionState.CANCELLED_TOMBSTONE
        assert tomb.cleanup_confirmed is True

        with pytest.raises(SandboxError, match="tombstone"):
            ledger.register_intent(_make_record(execution_id="exec-cancelled"))

        ledger.register_intent(_make_record(execution_id="exec-expired", deadline_at=50.0))
        ledger.transition("run-1", "exec-expired", ExecutionState.RUNNING, handle_id="h-exp")
        ledger.register_intent(_make_record(execution_id="exec-active", deadline_at=500.0))
        ledger.transition("run-1", "exec-active", ExecutionState.RUNNING, handle_id="h-act")

        expired = ledger.list_expired(now=100.0)
        assert [r.execution_id for r in expired] == ["exec-expired"]

        # Terminal cleanup does not overwrite independent audit_saved flag.
        receipt = MeteringReceipt(
            run_id="run-1",
            execution_id="exec-expired",
            physical_calls=2,
            usage_tokens={"input_tokens": 10, "output_tokens": 5, "total_tokens": 15},
            budget_rejections={},
            security_violations=(),
            audit_complete=True,
        )
        ledger.save_metering("run-1", "exec-expired", receipt)
        ledger.transition("run-1", "exec-expired", ExecutionState.DESTROYING)
        ledger.transition("run-1", "exec-expired", ExecutionState.CLEANUP_CONFIRMED)

        audit_saved, metering = ledger.get_metering("run-1", "exec-expired")
        assert audit_saved is True
        assert metering is not None and metering.get("physical_calls") == 2

        unconfirmed = ledger.list_unconfirmed()
        assert [r.execution_id for r in unconfirmed] == ["exec-active"]
    finally:
        ledger.close()
