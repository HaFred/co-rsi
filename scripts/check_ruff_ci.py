#!/usr/bin/env python3
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Run non-overlapping Ruff CI checks and emit a Markdown report only on failure."""

from __future__ import annotations

import argparse
import logging
import re
import shutil
import subprocess
import sys
from pathlib import Path

OUT_LOG = logging.getLogger(f"{__name__}.stdout")
ROOT = Path(__file__).resolve().parent.parent
PROD_PATHS = ("src", "library", "adapters", "plugins", "apps", "scripts")
PROD_RULES = ("F821", "F823", "TID251")
TEST_PATHS = ("tests/unit_tests", "tests/system_tests", "tests/support")
TEST_RULES = ("F821", "F823")
_CONCISE_RE = re.compile(r"^.+?:\d+:\d+:\s+.+$")


def find_ruff() -> str:
    """Locate the ruff binary inside the active Python environment or PATH."""
    sibling = Path(sys.executable).with_name("ruff")
    if sibling.is_file():
        return str(sibling)
    executable = shutil.which("ruff")
    if executable is None:
        raise FileNotFoundError("ruff executable not found")
    return str(Path(executable).absolute())


def run_scope(root: Path, ruff: str, paths: tuple[str, ...], rules: tuple[str, ...]) -> tuple[int, list[str], str]:
    """Run ruff over existing repository paths with an explicit non-overlapping rule list."""
    targets = [rel for rel in paths if (root / rel).exists()]
    if not targets:
        return 0, [], ""
    result = subprocess.run(
        [ruff, "check", "--no-fix", "--output-format=concise", "--select", ",".join(rules), "--", *targets],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode == 0:
        return 0, [], ""
    if result.returncode == 1:
        issues = [line for line in result.stdout.splitlines() if _CONCISE_RE.match(line)]
        return 1, issues, "" if issues else (result.stdout or result.stderr).strip()
    return result.returncode, [], (result.stderr or result.stdout).strip()


def render_markdown_report(prod_issues: list[str], test_issues: list[str], errors: list[str]) -> str:
    """Format Ruff Codecheck failures as concise Markdown for CI reporting."""
    total = len(prod_issues) + len(test_issues)
    lines = [
        "# Ruff Codecheck Report",
        "",
        f"检测到 {total} 处违例（测试规则：`{','.join(TEST_RULES)}`；生产规则：`{','.join(PROD_RULES)}`）。",
    ]
    sections = (
        ("Tests (`F821,F823`)", test_issues),
        ("Production (`F821,F823,TID251`)", prod_issues),
        ("Tool Errors", errors),
    )
    for title, items in sections:
        if not items:
            continue
        lines.extend(["", f"## {title}", "", "```text", *items, "```"])
    lines.extend(["", "本地复现：`uv run python scripts/check_ruff_ci.py`", ""])
    return "\n".join(lines)


def _write_report(report_path: Path | None, content: str) -> None:
    if report_path is None:
        return
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(content, encoding="utf-8")


def check_repository(root: Path, *, report_path: Path | None = None) -> int:
    """Check repo with Ruff CI scope; leave report_path absent when clean."""
    if report_path is not None and report_path.exists():
        report_path.unlink()
    try:
        ruff = find_ruff()
    except FileNotFoundError as exc:
        _write_report(report_path, render_markdown_report([], [], [str(exc)]))
        OUT_LOG.error("Ruff CI check failed: %s", exc)
        return 2

    prod_rc, prod_issues, prod_err = run_scope(root, ruff, PROD_PATHS, PROD_RULES)
    test_rc, test_issues, test_err = run_scope(root, ruff, TEST_PATHS, TEST_RULES)
    errors = [msg for msg in (prod_err, test_err) if msg]
    if max(prod_rc, test_rc) >= 2 or errors:
        _write_report(report_path, render_markdown_report(prod_issues, test_issues, errors))
        OUT_LOG.error("Ruff CI execution failed: %s", "; ".join(errors) or "unknown error")
        return 2
    if not prod_issues and not test_issues:
        OUT_LOG.info("Ruff CI check passed (0 issues)")
        return 0
    _write_report(report_path, render_markdown_report(prod_issues, test_issues, errors))
    for issue in (*test_issues, *prod_issues):
        OUT_LOG.error("%s", issue)
    return 1


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, help="Write Markdown report ONLY when issues or tool errors occur.")
    parser.add_argument("--root", type=Path, default=ROOT, help="Repository root to check.")
    args = parser.parse_args(argv)
    return check_repository(args.root.resolve(), report_path=args.report)


if __name__ == "__main__":
    OUT_LOG.setLevel(logging.INFO)
    OUT_LOG.addHandler(logging.StreamHandler(sys.stdout))
    OUT_LOG.propagate = False
    sys.exit(main())
