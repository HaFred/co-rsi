#!/usr/bin/env python3
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Operator-owned, single-task CO-RSI to Harbor 0.28 bridge.

This executable is deliberately separate from candidate snapshots. It does not
implement an Oracle or a verifier; Harbor owns both execution and scoring.
"""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import uuid
from datetime import datetime
from pathlib import Path


DATASET = "terminal-bench@2.0"
TASK_ID = "multi-source-data-merger"
SOURCE_KIND = "hf-mirror"
REVISION = "f2e8c75e23add71613117eecc9498f53bcd7e04e"
SKILL = "skills/terminal/SKILL.md"
IDENTITY = ("dataset", "source_kind", "revision", "task_id", "content_id",
            "repetition", "snapshot_id", "status")
TASK_FILES = {
    "environment/Dockerfile": "c95a40d3d35b473dc15ae1e8784ba7fb1725805c0583fc574dd2764325d75e4f",
    "environment/data/source_a/users.json": "75e51e2d3ab0bdba2269d7cf3757576f84f3ee2c13407d2db94289a5958a1778",
    "environment/data/source_b/users.csv": "8e87d16dc47d166edd8e56165955bad265b630d53d02762367c816affb5fa760",
    "environment/data/source_c/users.parquet": "23d1ea51c4170bdba53febb885a0f495e28de525a52667347b2932136b9a72fe",
    "instruction.md": "d1d28bb6e37f7a255a1b7f78aae8591f35c0494f33e4913392424ad954aab944",
    "solution/solve.sh": "1b3d0d50e31930d042495d48f4c8e95f1a9c1a979c803b7f7cec651322537e1e",
    "task.toml": "fc843176948791287d9d9cb0d31b1da0b4e5734d2c68b8d3746ceab5abdc559a",
    "tests/test.sh": "d5a00e64413c0e1ae452f38a1aa1a47c3ed7b4416bbfccae1a4c053025a336d1",
    "tests/test_outputs.py": "a070888930cf829aeca039771260b1386bda990ea805f313468d381ba3608ca5",
}
MAX_JSON_BYTES = 8 * 1024 * 1024
HEX64 = re.compile(r"[0-9a-f]{64}\Z")


def _json(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_JSON_BYTES:
        raise ValueError(f"Missing or oversized JSON artifact: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _timestamp(value):
    if not isinstance(value, str):
        raise ValueError("Missing Harbor phase timestamp")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Harbor phase timestamp must have timezone")
    return parsed


def _reward(raw):
    value = raw.strip()
    if value in (b"0", b"1"):
        return int(value)
    doc = json.loads(raw)
    if not isinstance(doc, dict) or set(doc) != {"reward"} or type(doc["reward"]) not in (int, float) or doc["reward"] not in (0, 1):
        raise ValueError("Invalid binary Harbor reward")
    return int(doc["reward"])


def _validate_request(request, output_dir):
    if not isinstance(request, dict) or set(request) != set(IDENTITY) | {"candidate_dir", "output_dir", "timeout"}:
        raise ValueError("Invalid CO-RSI bridge request")
    if (request["dataset"], request["source_kind"], request["revision"], request["task_id"], request["status"]) != (
        DATASET, SOURCE_KIND, REVISION, TASK_ID, "completed"
    ):
        raise ValueError("Unpinned task or source identity")
    if Path(request["output_dir"]).resolve() != output_dir.resolve():
        raise ValueError("Bridge output directory mismatch")
    if not isinstance(request["content_id"], str) or not HEX64.fullmatch(request["content_id"]):
        raise ValueError("Invalid candidate content ID")
    if not isinstance(request["snapshot_id"], str) or not HEX64.fullmatch(request["snapshot_id"]):
        raise ValueError("Invalid snapshot ID")
    if type(request["repetition"]) is not int or request["repetition"] < 0:
        raise ValueError("Invalid repetition")
    if type(request["timeout"]) not in (int, float) or not 0 < request["timeout"] <= 1800:
        raise ValueError("Invalid timeout")
    candidate = Path(request["candidate_dir"])
    if candidate.is_symlink() or not candidate.is_dir():
        raise ValueError("Missing candidate directory")
    entries = list(candidate.rglob("*"))
    if any(path.is_symlink() for path in entries):
        raise ValueError("Candidate contains a symlink")
    files = [path for path in entries if path.is_file()]
    if len(files) != 1 or files[0].relative_to(candidate).as_posix() != SKILL or files[0].is_symlink():
        raise ValueError("Candidate may contain only the terminal Skill")
    if not files[0].read_bytes().strip():
        raise ValueError("Candidate Skill is empty")
    return candidate / "skills/terminal"


def _validate_task(task_dir):
    if task_dir.is_symlink() or not task_dir.is_dir() or task_dir.name != TASK_ID:
        raise ValueError("Invalid pinned task directory")
    for relative, expected in TASK_FILES.items():
        path = task_dir / relative
        if path.is_symlink() or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Task input differs from pinned HF snapshot: {relative}")
    import tomllib
    task = tomllib.loads((task_dir / "task.toml").read_text(encoding="utf-8"))
    if task.get("environment", {}).get("docker_image") != "alexgshaw/multi-source-data-merger:20251031":
        raise ValueError("Unexpected task image")


def _expected_content_id(task_dir):
    instruction = (task_dir / "instruction.md").read_text(encoding="utf-8")
    identity = [DATASET, SOURCE_KIND, REVISION, TASK_ID, instruction]
    return hashlib.sha256(json.dumps(identity, ensure_ascii=False, sort_keys=True, allow_nan=False).encode("utf-8")).hexdigest()


def _validate_harbor_result(job_dir, task_dir, skill_dir, agent, model):
    job = _json(job_dir / "result.json")
    if not isinstance(job, dict) or job.get("n_total_trials") != 1:
        raise ValueError("Harbor must return exactly one trial")
    stats = job.get("stats", {})
    if not isinstance(stats, dict) or stats.get("n_completed_trials") != 1 or stats.get("n_errored_trials") != 0:
        raise ValueError("Harbor trial did not complete cleanly")
    # Harbor 0.28 stores the trial record under the job directory, separately from its summary.
    trial_paths = list(job_dir.glob("*/result.json"))
    if len(trial_paths) != 1:
        raise ValueError("Harbor must return exactly one trial result file")
    trial_path = trial_paths[0]
    trial_dir = trial_path.parent
    if trial_dir.is_symlink():
        raise ValueError("Harbor trial directory must not be a symlink")
    trial = _json(trial_path)
    if (not isinstance(trial, dict) or trial.get("trial_name") != trial_dir.name or
            not isinstance(trial.get("id"), str) or not trial["id"]):
        raise ValueError("Harbor trial directory and result identity mismatch")
    if "trial_results" in job:
        inline = job["trial_results"]
        if (not isinstance(inline, list) or len(inline) != 1 or
                not isinstance(inline[0], dict) or inline[0].get("id") != trial["id"]):
            raise ValueError("Harbor job and trial result differ")
    if (trial.get("task_name") != TASK_ID or
            Path(trial.get("task_id", {}).get("path", "")).resolve() != task_dir.resolve() or
            trial.get("exception_info") is not None or trial.get("reward_valid") is not True):
        raise ValueError("Harbor task identity or validity mismatch")
    if trial.get("step_results") not in (None, []):
        raise ValueError("Unexpected multi-step trial")
    config_agent = trial.get("config", {}).get("agent", {})
    skills = config_agent.get("skills", [])
    if (config_agent.get("name") != agent or config_agent.get("model_name") != model or
            len(skills) != 1 or Path(skills[0]).resolve() != skill_dir.resolve()):
        raise ValueError("Harbor Agent or Skill injection mismatch")
    agent_done = _timestamp(trial.get("agent_execution", {}).get("finished_at"))
    verifier_started = _timestamp(trial.get("verifier", {}).get("started_at"))
    if agent_done > verifier_started:
        raise ValueError("Verifier started before Agent finished")
    rewards = trial.get("verifier_result", {}).get("rewards", {})
    if not isinstance(rewards, dict) or set(rewards) != {"reward"}:
        raise ValueError("Harbor result has no single reward")
    verifier_dir = trial_dir / "verifier"
    if verifier_dir.is_symlink():
        raise ValueError("Harbor verifier directory must not be a symlink")
    present = [p for p in (verifier_dir / "reward.json", verifier_dir / "reward.txt") if p.exists()]
    if len(present) != 1 or present[0].is_symlink() or not present[0].is_file() or present[0].stat().st_size > 4096:
        raise ValueError("Harbor produced no unique bounded reward")
    raw = present[0].read_bytes()
    if type(rewards["reward"]) not in (int, float) or _reward(raw) != rewards["reward"]:
        raise ValueError("Harbor reward file disagrees with trial result")
    return present[0], raw


def run(request_path, output_dir):
    request = _json(request_path)
    skill_dir = _validate_request(request, output_dir)
    config_path = os.environ.get("CORSI_TB2_BRIDGE_CONFIG")
    if not config_path:
        raise ValueError("Set CORSI_TB2_BRIDGE_CONFIG to operator-owned JSON")
    config = _json(Path(config_path))
    if not isinstance(config, dict) or set(config) != {"task_dir", "jobs_dir", "harbor_executable", "agent", "model"}:
        raise ValueError("Invalid Harbor bridge config")
    task_dir = Path(config["task_dir"]).resolve()
    _validate_task(task_dir)
    if request["content_id"] != _expected_content_id(task_dir):
        raise ValueError("Task content ID does not match pinned instruction")
    jobs_dir = Path(config["jobs_dir"]).resolve()
    jobs_dir.mkdir(parents=True, exist_ok=True)
    if not jobs_dir.is_dir() or jobs_dir.is_symlink():
        raise ValueError("Invalid persistent Harbor job directory")
    harbor = Path(config["harbor_executable"])
    if not harbor.is_absolute() or not harbor.is_file() or not os.access(harbor, os.X_OK):
        raise ValueError("Trusted Harbor CLI executable is missing")
    agent, model = config["agent"], config["model"]
    if not isinstance(agent, str) or not agent or not isinstance(model, str) or not model:
        raise ValueError("Harbor Agent and model must be configured")
    job_name = "corsi-tb2-" + uuid.uuid4().hex
    command = [str(harbor), "run", "-p", str(task_dir), "-a", agent, "-m", model,
               "--skill", str(skill_dir.resolve()), "-o", str(jobs_dir), "--job-name", job_name,
               "-n", "1", "-k", "1", "-r", "0"]
    subprocess.run(command, cwd=jobs_dir, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                   timeout=request["timeout"], check=True)
    reward_path, raw = _validate_harbor_result(jobs_dir / job_name, task_dir, skill_dir, agent, model)
    receipt = {key: request[key] for key in IDENTITY}
    output_dir.joinpath("trial.json").write_text(json.dumps(receipt, sort_keys=True) + "\n", encoding="utf-8")
    shutil.copyfile(reward_path, output_dir / reward_path.name)


def main():
    if len(sys.argv) != 3:
        raise SystemExit("usage: harbor_bridge.py request.json output_dir")
    try:
        run(Path(sys.argv[1]), Path(sys.argv[2]))
    except (ValueError, OSError, subprocess.SubprocessError, TimeoutError) as exc:
        raise SystemExit(f"Harbor bridge failed: {type(exc).__name__}: {exc}") from None


if __name__ == "__main__":
    main()
