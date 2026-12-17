# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Unit tests for the non-overlapping CI Ruff check script."""

from __future__ import annotations

import shutil
from pathlib import Path

from scripts import check_ruff_ci
from tests.support.paths import PROJECT


def _seed_repo(root: Path) -> None:
    shutil.copyfile(PROJECT / "pyproject.toml", root / "pyproject.toml")


def test_clean_repo_writes_no_report_and_removes_stale_report(tmp_path: Path) -> None:
    _seed_repo(tmp_path)
    (tmp_path / "src").mkdir()
    (tmp_path / "src/mod.py").write_text("VALUE = 1\n", encoding="utf-8")
    test_dir = tmp_path / "tests/unit_tests"
    test_dir.mkdir(parents=True)
    (test_dir / "test_ok.py").write_text("def test_ok():\n    assert 1 == 1\n", encoding="utf-8")

    report = tmp_path / "artifacts/ruff_report.md"
    report.parent.mkdir(parents=True)
    report.write_text("stale report\n", encoding="utf-8")

    rc = check_ruff_ci.main(["--root", str(tmp_path), "--report", str(report)])
    assert rc == 0
    assert not report.exists()


def test_catches_test_f821_f823_and_ignores_test_f401_and_stdout(tmp_path: Path) -> None:
    _seed_repo(tmp_path)
    st_dir = tmp_path / "tests/system_tests"
    st_dir.mkdir(parents=True)
    (st_dir / "test_broken.py").write_text(
        "import os\n"
        "import sys\n\n"
        "later = 0\n\n"
        "def test_broken():\n"
        "    sys.stdout.write('ok\\n')\n"
        "    value = missing_name\n"
        "    _ = later\n"
        "    later = 1\n"
        "    return value\n",
        encoding="utf-8",
    )

    report = tmp_path / "ruff_report.md"
    rc = check_ruff_ci.main(["--root", str(tmp_path), "--report", str(report)])
    assert rc == 1
    assert report.is_file()
    text = report.read_text(encoding="utf-8")
    assert "undefined-name" in text
    assert "missing_name" in text
    assert "undefined-local-with-import" in text or "undefined-local" in text
    assert "`os` imported" not in text
    assert "sys.stdout.write" not in text


def test_catches_prod_tid251_and_f821_and_ignores_prod_f401(tmp_path: Path) -> None:
    _seed_repo(tmp_path)
    (tmp_path / "src").mkdir()
    (tmp_path / "src/demo.py").write_text(
        "import json\n"
        "import sys\n\n"
        "def run() -> int:\n"
        "    sys.stdout.write('bad\\n')\n"
        "    return missing_symbol\n",
        encoding="utf-8",
    )

    report = tmp_path / "ruff_report.md"
    rc = check_ruff_ci.main(["--root", str(tmp_path), "--report", str(report)])
    assert rc == 1
    assert report.is_file()
    text = report.read_text(encoding="utf-8")
    assert "banned-api" in text
    assert "sys.stdout.write" in text
    assert "missing_symbol" in text
    assert "`json` imported" not in text


def test_real_repository_passes_check_ruff_ci(tmp_path: Path) -> None:
    report = tmp_path / "ruff_report.md"
    rc = check_ruff_ci.main(["--report", str(report)])
    assert rc == 0
    assert not report.exists()
