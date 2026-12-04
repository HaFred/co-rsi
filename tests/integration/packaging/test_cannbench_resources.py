# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Production reading scope, public evidence and resource identity boundaries."""

import os
import subprocess

import pytest

from examples.cannbench_operator.knowledge.build_bundle import SKILLS, build_bundle
from examples.cannbench_operator.knowledge.knowledge_query import read, search


def test_bundle_filters_platform_status_backend_and_adapts_skills(tmp_path):
    local, upstream, knowledge, legacy = [
        tmp_path / p for p in ("local", "upstream", "knowledge", "legacy")
    ]
    for name in SKILLS:
        path = local / name
        path.mkdir(parents=True)
        (path / "SKILL.md").write_text(
            "# skill\n**当前环境**：A3 服务器，CANN 8.5.0\nUB 复用与扩满\n", encoding="utf-8"
        )
        (path / "a3").mkdir()
        (path / "a3/legacy.md").write_text("old")
        (path / "scripts").mkdir()
        (path / "scripts/benchmark.py").write_text("never expose executable experiments")
    legacy.mkdir()
    for name in ("arch-950", "memory-copy", "pipeline", "precision", "ub"):
        (legacy / f"{name}.md").write_text("# hardware")
    for name, branch, platform, status in (
        ("valid", "ops/ascendc", "950", "stable"),
        ("common", "common", "agnostic", "stable"),
        ("old", "ops/ascendc", "A3", "stable"),
        ("draft", "ops/ascendc", "950", "draft"),
        ("other", "ops/triton", "950", "stable"),
    ):
        path = knowledge / "knowledge" / branch / f"{name}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            f"---\ntitle: {name}\nstatus: {status}\nplatforms"
            f": [{platform}]\n---\nDataCopyPad signature",
            encoding="utf-8",
        )
    output = tmp_path / "bundle"
    manifest = build_bundle(
        output, local_skills=local, upstream_skills=upstream, knowledge=knowledge, legacy_kb=legacy
    )
    assert manifest["cards"] == 2
    assert not (output / "knowledge/ops/triton").exists()
    assert not list(output.rglob("legacy.md")) and not list(output.rglob("benchmark.py"))
    assert not (output / "kb/frameworks.md").exists()
    assert "用满 UB 为目标" in (output / "skills/ascendc-tiling-design/SKILL.md").read_text(
        encoding="utf-8"
    )
    results = search(output, "DataCopyPad")
    assert results["matches"] == 2
    assert all(r["status"] == "stable" for r in results["results"])
    card = results["results"][0]["path"]
    assert read(output, card).encode("utf-8") == (knowledge / card).read_bytes()
    with pytest.raises(ValueError, match="bundle-relative"):
        read(output, "../private.md")
    assert "完整工程重构" in (output / "skills/ascendc-perf-optimize/SKILL.md").read_text(
        encoding="utf-8"
    )
    with pytest.raises(FileExistsError):
        build_bundle(
            output,
            local_skills=local,
            upstream_skills=upstream,
            knowledge=knowledge,
            legacy_kb=legacy,
        )


@pytest.mark.skipif(not os.environ.get("CORSI_INSTALLED_PYTHON"), reason="installed-wheel"
" interpreter not selected")
def test_installed_cannbench_exposes_official_entry_and_knowledge(tmp_path):
    python = os.environ["CORSI_INSTALLED_PYTHON"]
    environment = dict(os.environ, PYTHONPATH="")
    environment.pop("PYTHONHOME", None)
    for module in ("examples.cannbench_operator.cannbench_product",
                   "examples.cannbench_operator.knowledge.build_bundle"):
        output = subprocess.check_output([python, "-m", module, "--help"],
                                         cwd=tmp_path, env=environment, text=True, timeout=30)
        assert "usage:" in output
    subprocess.run(
        [
            python,
            "-c",
            """
from examples.cannbench_operator.knowledge.build_bundle import ASSETS
from adapters.benchmarks.cannbench.measurements import measurement_sources
from corsi.agents.liteagent import RESOURCES
from examples.cannbench_operator import cannbench_product, checks, gate
from pathlib import Path
task = Path(cannbench_product.__file__).with_name('task')
assert all((task / name).is_file() for name in ('operators.yaml', 'task.json', 'DIAGN\
OSIS.md', 'IMPLEMENT.md', 'KNOWLEDGE.md'))
assert callable(checks.check_artifact) and callable(gate.admit)
from corsi.agents.liteagent.runner import validate_directory
from corsi.agents.liteagent.resources.runtime.workspace import selected_tools
assert 'site-packages' in str(ASSETS)
assert (ASSETS / 'ROUTING.md').is_file()
assert (ASSETS / 'skills/ascendc-perf-optimize/SKILL.md').is_file()
validate_directory(RESOURCES)
tools = RESOURCES / 'tools'
names = ['shell', 'web_search', 'web_fetch']
entries = selected_tools(lambda path: (RESOURCES / path).read_bytes(),
                         [f'tools/{path.name}' for path in tools.glob('*.py')], names)
assert [path for path, _ in entries] == ['tools/shell.py', 'tools/web.py', 'tools/web.py']
assert [schema['name'] for _, schema in entries] == names
assert all(path.is_file() for path in measurement_sources())
from adapters.benchmarks.cannbench.measurements.scripts import (
    run_kernel_experiment, run_profiled_evaluation,
)
import json
import subprocess
import sys
scripts = [Path(module.__file__) for module in (run_kernel_experiment, run_profiled_evaluation)]
assert all(path in measurement_sources() and "site-packages" in str(path) for path in scripts)

project = Path.cwd() / "kernel"
project.mkdir()
(project / "experiment.json").write_text(json.dumps(
    dict(schema_version=1, hypothesis="Wheel runner", metrics={"latency": "us"})))
(project / "build.sh").write_text("exit 0")
(project / "run.py").write_text(
    "def run(device): return {'passed': True, 'metrics': {'latency': device + 2}}")
result = Path.cwd() / "kernel.json"
subprocess.run([sys.executable, "-I", str(scripts[0]), str(project), str(result), "0"],
               check=True, timeout=10)
assert json.loads(result.read_text())["metrics"][0]["median"] == 2

official = Path.cwd() / "official"
helper = official / "src/kernel_eval/eval/perf_eval.py"
helper.parent.mkdir(parents=True)
original = "aic_metrics=torch_npu.profiler.AiCMetrics.AiCoreNone"
helper.write_text(original)
(official / "scripts").mkdir()
(official / "scripts/run_evaluation.sh").write_text(
    'cat src/kernel_eval/eval/perf_eval.py; echo " $1"')
staged = Path.cwd() / "staged"
staged.mkdir()
wrapper = staged / scripts[1].name
wrapper.write_bytes(scripts[1].read_bytes())
output = subprocess.check_output([sys.executable, "-I", str(wrapper), "Memory", "one-case"],
                                 cwd=official, text=True, timeout=10)
assert output.strip() == original.replace("AiCoreNone", "Memory") + " one-case"
assert helper.read_text() == original

from importlib.util import find_spec
for removed in (
    "operator_probe_client", "probe_client", "probe_mailbox", "operator_probe", "probe_service",
):
    assert find_spec("adapters.benchmarks.cannbench." + removed) is None
assert find_spec("corsi.adapters.workers.agentic.workswarm_tools") is not None
""",
        ],
        check=True,
        cwd=tmp_path,
        env=environment,
        timeout=30,
    )

