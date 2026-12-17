# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Unit tests for scripts/check_pr_st.py and scripts/st_selection.json."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from scripts import check_pr_st as st
from tests.support.paths import PROJECT

pytestmark = pytest.mark.unit


def _init_temp_git_repo(tmp_path: Path, files: dict[str, str]) -> tuple[Path, str, str]:
    repo = tmp_path / "repo"
    repo.mkdir()
    git = st.git_executable()
    subprocess.run([git, "init", "-q"], cwd=repo, check=True)
    subprocess.run([git, "symbolic-ref", "HEAD", "refs/heads/main"], cwd=repo, check=True)
    subprocess.run([git, "config", "user.name", "Tester"], cwd=repo, check=True)
    subprocess.run([git, "config", "user.email", "tester@example.com"], cwd=repo, check=True)
    for rel, content in files.items():
        target = repo / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    subprocess.run([git, "add", "."], cwd=repo, check=True)
    subprocess.run([git, "commit", "-q", "-m", "base"], cwd=repo, check=True)
    base_sha = st.git_resolve(repo, "HEAD")
    return repo, git, base_sha


def test_repo_st_selection_rules_valid_and_tiers_match() -> None:
    paths = st.repo_inventory(PROJECT)
    rules = st.load_st_rules(PROJECT, repo_paths=paths)
    assert rules["version"] == 1
    assert len(rules["groups"]) >= 30
    for name, group in rules["groups"].items():
        for target in group["replay_e2e"]:
            tiers = st._inspect_st_file_tiers(PROJECT, target, rules)  # noqa: SLF001
            assert "replay_e2e" in tiers, f"{name}: {target} missing replay_e2e marker"
        for target in group["live_env"]:
            tiers = st._inspect_st_file_tiers(PROJECT, target, rules)  # noqa: SLF001
            assert "live_env" in tiers, f"{name}: {target} missing live_env marker"


def test_longest_prefix_specificity_and_exemptions() -> None:
    rules = st.load_st_rules(PROJECT)

    meta_plan = st.build_st_plan(
        PROJECT,
        [st.ChangedEntry("M", "src/corsi/run/meta_agent/loop.py")],
        rules,
        ci_smoke_files=set(),
    )
    assert list(meta_plan.matched_groups) == ["run-meta-agent"]
    assert meta_plan.replay_e2e_local == ["tests/system_tests/run/test_meta_agent_end_to_end.py"]

    lite_plan = st.build_st_plan(
        PROJECT,
        [st.ChangedEntry("M", "src/corsi/agents/liteagent/runner.py")],
        rules,
        ci_smoke_files=set(),
    )
    assert list(lite_plan.matched_groups) == ["agents-liteagent"]

    run_plan = st.build_st_plan(
        PROJECT,
        [st.ChangedEntry("M", "src/corsi/run/experiment.py")],
        rules,
        ci_smoke_files=set(),
    )
    assert list(run_plan.matched_groups) == ["run-and-cli"]

    doctor_plan = st.build_st_plan(
        PROJECT,
        [st.ChangedEntry("M", "src/corsi/doctor.py")],
        rules,
    )
    assert doctor_plan.ci_covered == ["tests/system_tests/cli/test_doctor.py"]
    assert doctor_plan.replay_e2e_local == []

    exempt_plan = st.build_st_plan(
        PROJECT,
        [
            st.ChangedEntry("M", "docs/testing.md"),
            st.ChangedEntry("M", ".agents/skills/corsi-review/SKILL.md"),
            st.ChangedEntry("M", "tests/unit_tests/test_agent_lint.py"),
            st.ChangedEntry("M", "README.md"),
        ],
        rules,
    )
    assert exempt_plan.relevant_paths == []
    assert exempt_plan.replay_e2e_local == []
    assert exempt_plan.live_env == []


def test_commit_freshness_rejects_stale_or_working_tree_commit() -> None:
    rules = {
        "version": 1,
        "exempt_prefixes": ["docs/"],
        "exempt_files": [],
        "groups": {
            "sample": {
                "sources": ["src/pkg/"],
                "replay_e2e": ["tests/system_tests/pkg/test_replay.py"],
                "live_env": [],
            }
        },
    }
    plan = st.build_st_plan(PROJECT, [st.ChangedEntry("M", "src/pkg/a.py")], rules, ci_smoke_files=set())
    head_sha = "a1b2c3d4e5f6" + "0" * 28
    report_data = {
        "head_sha": head_sha,
        "replay_e2e": [
            {
                "target": "tests/system_tests/pkg/test_replay.py",
                "status": "passed",
                "passed": 2,
                "failed": 0,
                "errors": 0,
                "skipped": 0,
                "note": "-",
            }
        ],
        "live_env": [],
        "ci_covered": [],
    }
    md_short = st.render_report_markdown(report_data)
    assert f"ST Commit: `{head_sha[:12]}`" in md_short
    assert st.verify_report(plan, md_short, expected_head_sha=head_sha).ok is True

    md_full = md_short.replace(head_sha[:12], head_sha)
    assert st.verify_report(plan, md_full, expected_head_sha=head_sha).ok is True

    other_sha = "f" * 40
    stale = st.verify_report(plan, md_short, expected_head_sha=other_sha)
    assert stale.ok is False
    assert any("Stale ST report" in err for err in stale.errors)

    wt_report = st.verify_report(
        plan,
        st.render_report_markdown({**report_data, "head_sha": "working-tree"}),
        expected_head_sha=head_sha,
    )
    assert wt_report.ok is False
    assert any("working-tree" in err for err in wt_report.errors)

    missing_commit = st.verify_report(
        plan,
        "\n".join(md_short.splitlines()[2:]),
        expected_head_sha=head_sha,
    )
    assert missing_commit.ok is False
    assert any("missing ST Commit" in err for err in missing_commit.errors)


def test_report_rendering_parsing_and_verification_rules() -> None:
    rules = {
        "version": 1,
        "exempt_prefixes": ["docs/"],
        "exempt_files": [],
        "groups": {
            "sample": {
                "sources": ["src/pkg/"],
                "replay_e2e": ["tests/system_tests/pkg/test_replay.py"],
                "live_env": ["tests/system_tests/pkg/test_live.py"],
            }
        },
    }
    plan = st.build_st_plan(PROJECT, [st.ChangedEntry("M", "src/pkg/a.py")], rules, ci_smoke_files=set())
    head_sha = "a" * 40
    report_data = {
        "head_sha": head_sha,
        "replay_e2e": [
            {
                "target": "tests/system_tests/pkg/test_replay.py",
                "status": "passed",
                "passed": 2,
                "failed": 0,
                "errors": 0,
                "skipped": 0,
                "note": "-",
            }
        ],
        "live_env": [
            {
                "target": "tests/system_tests/pkg/test_live.py",
                "status": "skipped",
                "passed": 0,
                "failed": 0,
                "errors": 0,
                "skipped": 0,
                "note": "no docker daemon on laptop",
            }
        ],
        "ci_covered": [],
    }
    md = st.render_report_markdown(report_data)
    assert "<details>" not in md
    assert "corsi-st-receipt" not in md
    assert "耗时" not in md
    assert "<!--" not in md
    assert "| `replay_e2e` | `tests/system_tests/pkg/test_replay.py` | `2 passed` | - |" in md
    assert "| `live_env` | `tests/system_tests/pkg/test_live.py` | `skipped` | no docker daemon on laptop |" in md

    body = "PR description\n\n" + md
    ok_report = st.verify_report(plan, body, expected_head_sha=head_sha, strict_live=False)
    assert ok_report.ok is True
    assert ok_report.skipped_live_env == ["tests/system_tests/pkg/test_live.py"]
    assert ok_report.warnings

    strict_report = st.verify_report(plan, body, expected_head_sha=head_sha, strict_live=True)
    assert strict_report.ok is False
    assert any("--strict-live" in err for err in strict_report.errors)

    # Empty or '-' skip reason on live_env must fail even without --strict-live.
    no_reason = json.loads(json.dumps(report_data))
    no_reason["live_env"][0]["note"] = "-"
    assert st.verify_report(plan, st.render_report_markdown(no_reason), expected_head_sha=head_sha).ok is False

    # Partial skipped replay_e2e must fail.
    partial_skipped = json.loads(json.dumps(report_data))
    partial_skipped["replay_e2e"][0]["skipped"] = 1
    assert st.verify_report(plan, st.render_report_markdown(partial_skipped), expected_head_sha=head_sha).ok is False

    # Whole skipped replay_e2e must fail.
    all_skipped = json.loads(json.dumps(report_data))
    all_skipped["replay_e2e"][0]["status"] = "skipped"
    assert st.verify_report(plan, st.render_report_markdown(all_skipped), expected_head_sha=head_sha).ok is False

    # Missing replay_e2e row must fail.
    missing_row = body.replace("| `replay_e2e` | `tests/system_tests/pkg/test_replay.py` | `2 passed` | - |", "")
    assert st.verify_report(plan, missing_row, expected_head_sha=head_sha).ok is False


def test_run_local_executes_pytest_and_compatible_with_gitcode_comments(tmp_path: Path) -> None:
    st_file = "tests/system_tests/sample/test_sample_replay.py"
    repo, git, base_sha = _init_temp_git_repo(
        tmp_path,
        {
            "pyproject.toml": '[tool.pytest.ini_options]\nmarkers = ["replay_e2e", "live_env"]\n',
            "scripts/ut_selection.json": '{"base": [], "replay_e2e": [], "groups": {}}\n',
            "scripts/st_selection.json": json.dumps(
                {
                    "version": 1,
                    "exempt_prefixes": ["docs/"],
                    "exempt_files": [],
                    "groups": {
                        "pkg": {
                            "sources": ["src/pkg/"],
                            "replay_e2e": [st_file],
                            "live_env": [],
                        }
                    },
                }
            ),
            "src/pkg/mod.py": "X = 1\n",
            st_file: (
                "import pytest\n"
                "pytestmark = pytest.mark.replay_e2e\n"
                "def test_ok():\n"
                "    assert 1 + 1 == 2\n"
            ),
        },
    )
    (repo / "src/pkg/mod.py").write_text("X = 2\n", encoding="utf-8")
    subprocess.run([git, "commit", "-q", "-am", "edit mod"], cwd=repo, check=True)
    head_sha = st.git_resolve(repo, "HEAD")

    rules = st.load_st_rules(repo)
    changes, label = st.collect_local_changes(repo, base=base_sha, head=head_sha)
    plan = st.build_st_plan(repo, changes, rules)
    report_data, passed = st.execute_local_st(repo, plan, head_sha=label)
    assert passed is True
    assert report_data["replay_e2e"][0]["passed"] == 1
    assert report_data["replay_e2e"][0]["failed"] == 0
    md = st.render_report_markdown(report_data)
    assert md.startswith("ST Commit: ") and "<details>" not in md and "<!--" not in md
    assert "1 passed" in md
    assert st.verify_report(plan, md, expected_head_sha=label).ok is True

    # Ensure appending the ST report to the zh-CN PR template preserves all gitcode template comments.
    gitcode_path = PROJECT / ".agents/skills/corsi-contribute/scripts/gitcode.py"
    spec = importlib.util.spec_from_file_location("corsi_gitcode_mod", gitcode_path)
    assert spec is not None and spec.loader is not None
    gitcode_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gitcode_mod)
    template_text = (PROJECT / ".gitcode/PULL_REQUEST_TEMPLATE.zh-CN.md").read_text(encoding="utf-8")
    gitcode_mod.check_pr_comments(template_text + "\n\n" + md, "zh-CN")


def test_check_pr_remote_against_mock_gitcode_api(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    seen_auth: list[str] = []
    head_sha = "9" * 40
    changed_file = "src/corsi/kernel/runtime.py"

    rules = st.load_st_rules(PROJECT)
    plan = st.build_st_plan(PROJECT, [st.ChangedEntry("M", changed_file)], rules)
    valid_report = {
        "head_sha": head_sha,
        "replay_e2e": [
            {
                "target": target,
                "status": "passed",
                "passed": 2,
                "failed": 0,
                "errors": 0,
                "skipped": 0,
                "note": "-",
            }
            for target in plan.replay_e2e_local
        ],
        "live_env": [],
        "ci_covered": plan.ci_covered,
    }
    pr_body_holder = {"body": st.render_report_markdown(valid_report)}

    class _MockServer(ThreadingHTTPServer):
        daemon_threads = True

        def handle_error(self, request: object, client_address: object) -> None:
            exc = sys.exc_info()[1]
            if isinstance(exc, (BrokenPipeError, ConnectionResetError)):
                return
            super().handle_error(request, client_address)

    class _Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *_: object) -> None:
            pass

        def do_GET(self) -> None:  # noqa: N802
            self.close_connection = True
            seen_auth.append(self.headers.get("Authorization", ""))
            if self.path == "/api/v5/repos/openJiuwen/co-rsi/pulls/42":
                payload = {"number": 42, "body": pr_body_holder["body"], "head": {"sha": head_sha}}
            elif self.path.startswith("/api/v5/repos/openJiuwen/co-rsi/pulls/42/files"):
                payload = [{"filename": changed_file, "status": "modified"}]
            else:
                self.send_response(404)
                self.end_headers()
                return
            encoded = json.dumps(payload).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)

    srv = _MockServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
    thread.start()
    try:
        api_base = f"http://127.0.0.1:{srv.server_port}/api/v5"
        monkeypatch.setenv("GITCODE_TOKEN", "secret-pat-value")
        rc_ok = st.main(
            [
                "--check-pr",
                "--repo",
                "openJiuwen/co-rsi",
                "--pr",
                "42",
                "--api-base",
                api_base,
            ]
        )
        assert rc_ok == 0
        assert seen_auth == ["Bearer secret-pat-value", "Bearer secret-pat-value"]

        pr_body_holder["body"] = "No ST report here"
        rc_fail = st.main(
            [
                "--check-pr",
                "--repo",
                "openJiuwen/co-rsi",
                "--pr",
                "42",
                "--api-base",
                api_base,
            ]
        )
        assert rc_fail == 1

        stale_report = {**valid_report, "head_sha": "8" * 40}
        pr_body_holder["body"] = st.render_report_markdown(stale_report)
        rc_stale = st.main(
            [
                "--check-pr",
                "--repo",
                "openJiuwen/co-rsi",
                "--pr",
                "42",
                "--api-base",
                api_base,
            ]
        )
        assert rc_stale == 1
    finally:
        srv.shutdown()
        srv.server_close()
        thread.join(timeout=5)


def test_resolve_gitcode_token_errors_when_missing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GITCODE_TOKEN", raising=False)
    with pytest.raises(ValueError, match="Missing GITCODE_TOKEN"):
        st.resolve_gitcode_token(tmp_path)


def test_collect_local_changes_uses_merge_base(tmp_path: Path) -> None:
    repo, git, base_sha = _init_temp_git_repo(
        tmp_path,
        {
            "src/corsi/kernel/mod.py": "VAL = 1\n",
            "src/corsi/run/other.py": "OTHER = 1\n",
        },
    )
    subprocess.run([git, "checkout", "-q", "-b", "feat"], cwd=repo, check=True)
    (repo / "src/corsi/kernel/mod.py").write_text("VAL = 2\n", encoding="utf-8")
    subprocess.run([git, "commit", "-q", "-am", "feat change"], cwd=repo, check=True)
    feat_sha = st.git_resolve(repo, "HEAD")

    # Advance main with an unrelated file after feat branched off.
    subprocess.run([git, "checkout", "-q", base_sha], cwd=repo, check=True)
    subprocess.run([git, "checkout", "-q", "-b", "develop-ahead"], cwd=repo, check=True)
    (repo / "src/corsi/run/other.py").write_text("OTHER = 2\n", encoding="utf-8")
    subprocess.run([git, "commit", "-q", "-am", "upstream advance"], cwd=repo, check=True)
    develop_sha = st.git_resolve(repo, "HEAD")

    changes, label = st.collect_local_changes(repo, base=develop_sha, head=feat_sha)
    assert [entry.path for entry in changes] == ["src/corsi/kernel/mod.py"]
    assert label == feat_sha


def test_main_plan_json_writes_to_stdout(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    st_file = "tests/system_tests/pkg/test_pkg.py"
    repo, git, base_sha = _init_temp_git_repo(
        tmp_path,
        {
            "scripts/st_selection.json": json.dumps(
                {
                    "version": 1,
                    "exempt_prefixes": ["scripts/"],
                    "exempt_files": [],
                    "groups": {
                        "pkg": {
                            "sources": ["src/pkg/"],
                            "replay_e2e": [st_file],
                            "live_env": [],
                        }
                    },
                }
            ),
            "src/pkg/mod.py": "X = 1\n",
            st_file: "import pytest\npytestmark = pytest.mark.replay_e2e\ndef test_ok():\n    assert True\n",
        },
    )
    (repo / "src/pkg/mod.py").write_text("X = 2\n", encoding="utf-8")
    subprocess.run([git, "commit", "-q", "-am", "edit mod"], cwd=repo, check=True)
    head_sha = st.git_resolve(repo, "HEAD")

    monkeypatch.setattr(st, "ROOT", repo)
    rc = st.main(["--plan", "--json", "--base", base_sha, "--head", head_sha])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["relevant_paths"] == ["src/pkg/mod.py"]
    assert payload["replay_e2e_local"] == [st_file]

