# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Supported MiniAgent profiles publish the files advertised to the planner."""

import json
import subprocess
import sys

import pytest

from corsi.agents.miniagent import _entry, benchmark_files, materialize_benchmark


@pytest.mark.parametrize("profile", ["text", "benchmark-initial", "benchmark-evolution"])
def test_profile_inventory_matches_materialized_files(tmp_path, profile):
    root = materialize_benchmark(tmp_path / "candidate", profile=profile)
    actual = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    assert actual == set(benchmark_files(profile))


@pytest.mark.parametrize("has_layout_marker", [False, True])
def test_isolated_entry_uses_snapshot_import_layout(tmp_path, has_layout_marker):
    root = materialize_benchmark(tmp_path / "candidate")
    if not has_layout_marker:
        (root / "runtime-layout.txt").unlink()
    (root / "candidate_root_helper.py").write_text("value = 'legacy'\n")
    (root / "runtime/helper.py").write_text("value = 'package'\n")
    (root / "runtime/agent.py").write_text(
        "from importlib.util import find_spec\n"
        "from .helper import value\n"
        "async def run(**kwargs):\n"
        "    if find_spec('candidate_root_helper') is None:\n"
        "        return value\n"
        "    from candidate_root_helper import value as legacy_value\n"
        "    return legacy_value\n"
    )
    result = subprocess.run(
        [sys.executable, "-I", "-B", _entry.__file__], cwd=tmp_path,
        input=json.dumps({"workspace_dir": str(root)}), capture_output=True,
        text=True, timeout=30, check=True,
    )
    assert json.loads(result.stdout) == {"result": "package"}
