# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Release check against an installed wheel, outside every source checkout.

Set CORSI_INSTALLED_PYTHON to an interpreter built from A's lock with the wheel
installed. This test never installs packages or calls an external provider.
"""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

from tests.support.benchmark_sources import searchqa_source as searchqa_source_fixture
from tests.support.liteagent_http import provider

__all__ = ["searchqa_source_fixture"]


@pytest.mark.skipif(
    not os.environ.get("CORSI_INSTALLED_PYTHON"), reason="installed-wheel interpreter not selected"
)
def test_installed_wheel_check_prepare_relocate_run_resume(tmp_path):
    python = os.environ["CORSI_INSTALLED_PYTHON"]
    environment = dict(os.environ, PYTHONPATH="")
    environment.pop("PYTHONHOME", None)
    origin = subprocess.check_output(
        [python, "-c", "import corsi; print(corsi.__file__)"],
        cwd=tmp_path,
        env=environment,
        text=True,
    ).strip()
    assert "site-packages" in origin
    requests = []

    def transform(response):
        request = requests[-1]
        messages = request["messages"]
        text = str(messages)
        can_edit = any(
            tool["function"]["name"] == "write_file" for tool in request.get("tools", [])
        )
        choice = response["choices"][0]
        if "baseline_texts" in text:
            choice["message"]["content"] = json.dumps({
                "prompts/system.md": "WHEEL_MARKER: follow the requested task format.",
            })
        elif can_edit and not any(message["role"] == "tool" for message in messages):
            choice.update(
                finish_reason="tool_calls",
                message=dict(
                    role="assistant",
                    content=None,
                    tool_calls=[
                        dict(
                            id="edit",
                            type="function",
                            function=dict(
                                name="write_file",
                                arguments=json.dumps(
                                    dict(
                                        path="prompts/system.md",
                                        content="WHEEL_MARKER: follow the requested task format.",
                                    )
                                ),
                            ),
                        )
                    ],
                ),
            )
        elif "Analyze Train feedback" in text:
            choice["message"]["content"] = "Follow the requested output format."
        elif "WHEEL_MARKER" in text:
            answers = [
                ("18 + 24", "42"),
                ("1.25 times 2", "2.5"),
                ("9 greater than 12", "false"),
                ("person's name is Lin", '{"name":"Lin"}'),
            ]
            choice["message"]["content"] = next(
                (answer for prompt, answer in answers if prompt in text), "done"
            )
        else:
            choice["message"]["content"] = "wrong"

    def command(*arguments, env=None):
        result = subprocess.run(
            [python, "-m", "corsi", *map(str, arguments), "--format", "json"],
            cwd=tmp_path,
            env=environment if env is None else env,
            text=True,
            capture_output=True,
            timeout=240,
        )
        assert result.returncode == 0, result.stderr
        return json.loads(result.stdout)

    assert command("agent", "check")["ready"]
    # Test-only material is transferred as an external Recipe, independently of the wheel.
    from tests.agents.smoke_recipe import prepare

    prepare(tmp_path / "prepared", external_benchmark=True)
    recipes = subprocess.check_output(
        [
            python,
            "-c",
            """
from importlib.resources import files
from pathlib import Path
import sys
import yaml
from corsi.kernel.recipe import normalize_recipe
from corsi.kernel.runtime import operator_class
assert files('examples').joinpath('artifact_optimization/artifact_single.yaml').is_file()
assert files('examples').joinpath('artifact_optimization/artifact_group.yaml').is_file()
from library.algorithms.ace.operators._shared.ace import playbook
assert callable(playbook.split)
modules = {item.name for item in files('library.common.operators').iterdir()
           if item.name.endswith('.py')}
assert modules == {'__init__.py', '_artifact_task.py', '_task_function.py'}
base_path = Path(sys.argv[1])
base = yaml.safe_load(base_path.read_text())
for name in ('gepa', 'ace', 'ahe', 'opro', 'rrsi'):
    resource = files('library').joinpath('algorithms', name, 'recipe.yaml')
    overlay = yaml.safe_load(resource.read_text())
    config = dict(base, orchestrator=overlay['orchestrator'], loop={**base['loop'], *\
*overlay['loop']})
    normalized = normalize_recipe(config, base_dir=base_path.parent, components=False)
    operators = normalized.config['orchestrator']['operators']
    if name == 'ahe':
        assert operators['gate']['name'] == 'AHEAttributionGate'
        assert operator_class(operators['filter']).__name__ == 'AHEManifestFilter'
    if name == 'opro':
        assert operator_class(operators['filter']).__name__ == 'ResourceGuard'
    print(name, len(operators))
""",
            str(tmp_path / "prepared" / "recipe.yaml"),
        ],
        cwd=tmp_path,
        env=environment,
        text=True,
    )
    assert recipes.splitlines() == ["gepa 6", "ace 4", "ahe 5", "opro 3", "rrsi 6"]
    assert (
        command("agent", "plan", "--config", "builtin:searchqa/searchqa.yaml")["status"]
        == "planned"
    )
    for backend in ("codex", "dsh", "pi", "claude"):
        packed = command("agent", "plan", "--config", f"builtin:hello_world/{backend}.yaml")
        assert packed["status"] == "planned"
        assert packed["config"]["agent"]["backend"] == backend
        assert packed["config"]["mode"] == "baseline"
        assert packed["config"]["benchmark"]["config"]["counts"] == dict(train=0, val=0, test=1)
    codex_recipe = Path(
        __file__
    ).resolve().parents[3] / "tests/fixtures/evolution/codex-searchqa.yaml"
    packed = command("agent", "plan", "--config", str(codex_recipe))
    assert packed["config"]["agent"]["backend"] == "codex"
    assert packed["config"]["mode"] == "evolution"
    # Planning the external Target requires /opt/corsi-backends/jiuwenswarm.
    # Loading the bundled YAML is independent of that managed environment.
    config = subprocess.check_output(
        [
            python,
            "-c",
            """
import json
from corsi.run.experiment import load_experiment
print(json.dumps(load_experiment('builtin:hello_world/jiuwenswarm.yaml')['config']))
""",
        ],
        cwd=tmp_path,
        env=environment,
        text=True,
    )
    jiuwen = json.loads(config)
    assert jiuwen["agent"]["backend"] == "jiuwenswarm"
    assert jiuwen["benchmark"]["config"]["counts"] == {"train": 0, "val": 0, "test": 1}
    assert all(
        not (Path(origin).parent / relative).exists()
        for relative in ("scenarios", "tests", "experiments")
    )
    shutil.move(tmp_path / "prepared", tmp_path / "relocated")
    with provider(transform=transform) as (llm, recorded):
        requests = recorded
        configured = dict(
            environment,
            PYTHONPATH=str(tmp_path / "relocated"),
            OPENAI_API_KEY=llm["api_key"],
            OPENAI_BASE_URL=llm["base_url"],
            MODEL_NAME=llm["model_name"],
        )
        result = command(
            "run",
            "--recipe",
            tmp_path / "relocated/recipe.yaml",
            "--output",
            tmp_path / "run",
            env=configured,
        )
        assert result["attempts"][0]["terminal"]["event"]["status"] == "promoted"
        assert result["usage"]["known_calls"] == len(requests)
        assert result["usage"]["known_tokens"] == 6 * len(requests)
        count = len(requests)
        without_credentials = {
            key: value
            for key, value in environment.items()
            if key not in ("OPENAI_API_KEY", "OPENAI_BASE_URL", "MODEL_NAME")
        }
        assert command("run", "--resume", "--output", tmp_path / "run", env=configured) == result
        assert len(requests) == count
        assert command("report", "--output", tmp_path / "run", env=without_credentials)[
            "complete_read"
        ]


        recipe_path = tmp_path / "relocated" / "recipe.yaml"
        recipe = yaml.safe_load(recipe_path.read_text())
        library = Path(origin).parents[1] / "library"
        opro = yaml.safe_load((library / "algorithms/opro/recipe.yaml").read_text())
        recipe["orchestrator"] = opro["orchestrator"]
        recipe["orchestrator"]["config"]["candidate_count"] = 1
        recipe["loop"].update(opro["loop"], max_attempts=1)
        recipe_path.write_text(yaml.safe_dump(recipe))
        opro_run = tmp_path / "opro"
        result = command("run", "--recipe", recipe_path, "--output", opro_run, env=configured)
        assert result["attempts"][0]["terminal"]["event"]["status"] == "evaluated"
        assert (
            result["selected_evaluation"]["evaluation_id"]
            == "attempt-0-candidate-0:candidate-train"
        )
        report = command("report", "--output", opro_run, env=without_credentials)
        assert [row["split"] for row in report["evaluations"]] == ["train", "train"]
        count = len(requests)
        assert command("run", "--resume", "--output", opro_run, env=configured) == result
        assert len(requests) == count


@pytest.mark.skipif(
    not os.environ.get("CORSI_INSTALLED_PYTHON"), reason="installed-wheel interpreter not selected"
)
def test_installed_wheel_runs_one_experiment_yaml(tmp_path, searchqa_source):
    import re

    from adapters.benchmarks.searchqa import data

    python = os.environ["CORSI_INSTALLED_PYTHON"]
    environment = dict(os.environ, PYTHONPATH="")
    environment.pop("PYTHONHOME", None)
    origin = Path(
        subprocess.check_output(
            [python, "-c", "import corsi; print(corsi.__file__)"],
            cwd=tmp_path,
            env=environment,
            text=True,
        ).strip()
    )
    assert "site-packages" in str(origin)
    source = data.definition()
    fixture_path = tmp_path / "local_data"
    fixture_path.mkdir()
    (fixture_path / "sitecustomize.py").write_text(
        "from adapters.benchmarks.searchqa import data\n"
        f"data.definition = lambda: {source!r}\n"
        """
import os
import signal
from corsi.substrate.evaluation.evaluation_records import EvaluationRecorder

if os.environ.get("CORSI_TEST_INTERRUPT_AFTER_GRADE"):
    record = EvaluationRecorder.__call__

    def record_and_interrupt(self, fact):
        record(self, fact)
        if fact["kind"] == "item":
            os.kill(os.getpid(), signal.SIGKILL)

    EvaluationRecorder.__call__ = record_and_interrupt
"""
    )
    cache = tmp_path / "cache"
    shutil.copytree(searchqa_source, cache / source["cache_key"])
    directory = tmp_path / "standalone"
    directory.mkdir()
    path = directory / "experiment.yaml"

    def command(*args):
        run = subprocess.run(
            [python, "-m", "corsi", *map(str, args), "--format", "json"],
            cwd=directory,
            env=environment,
            capture_output=True,
            text=True,
            timeout=90,
        )
        assert run.returncode == 0, run.stderr or run.stdout
        return json.loads(run.stdout)

    config = command("agent", "plan", "--config", "builtin:searchqa/searchqa.yaml")["config"]
    assert config["schema_version"] == 3
    config["agent"]["resources"] = "text"
    config["benchmark"]["config"]["counts"] = {"train": 1, "val": 1, "test": 1}
    config["training"] = None
    config.pop("evolution")
    target = config["agent"]["target"]
    for key in (
        "container_image",
        "enable_file_tools",
        "model_only_network",
        "trusted_model_gateway",
        "upstream_stream",
    ):
        target.pop(key, None)
    target.update(max_turns=1, max_tokens=256)
    path.write_text(yaml.safe_dump(config))
    assert list(directory.iterdir()) == [path]

    requests = []

    def answer(response):
        match = re.search(r"test question (\d+)\?", str(requests[-1]["messages"]))
        assert match
        response["choices"][0]["message"]["content"] = "alias " + match[1]

    # Subprocesses load the installed wheel with a local pin for the fixture data.
    environment["PYTHONPATH"] = str(fixture_path)
    with provider(transform=answer) as (llm, recorded):
        requests = recorded
        environment.update(
            OPENAI_API_KEY=llm["api_key"],
            OPENAI_BASE_URL=llm["base_url"],
            MODEL_NAME=llm["model_name"],
        )
        root = tmp_path / "evaluated"
        interrupted = subprocess.run(
            [python, "-m", "corsi", "evaluate", "--config", str(path), "--output", str(root),
             "--dataset-cache", str(cache), "--offline", "--format", "json"],
            cwd=directory, env=dict(environment, CORSI_TEST_INTERRUPT_AFTER_GRADE="1"),
            capture_output=True, text=True, timeout=90,
        )
        assert interrupted.returncode == -9, interrupted.stderr
        assert len(requests) == 1
        path.unlink()
        result = command("evaluate", "--resume", "--output", root)
        assert result["final_complete"] and result["metrics"]["correct"] == 1
        receipt = json.loads((root / "reports/experiment.json").read_text())
        assert receipt["operation"] == "evaluate"
        recipe = yaml.safe_load((root / "input/recipe.yaml").read_text())
        assert recipe["loop"]["max_attempts"] == 0
        assert recipe["orchestrator"]["use"] == "evaluation"
        assert recipe["worker"] is None
        assert command("evaluate", "--resume", "--output", root)["metrics"] == result["metrics"]
        assert command("run", "--resume", "--output", root)["reason"] == "evaluation_only"
        assert len(requests) == 1


@pytest.mark.skipif(
    not os.environ.get("CORSI_INSTALLED_PYTHON"), reason="installed-wheel interpreter not selected"
)
def test_installed_wheel_runs_and_resumes_paper_recipe(tmp_path):
    from tests.integration.pipelines import paper_worker

    shutil.copyfile(paper_worker.__file__, tmp_path / "paper_worker.py")
    environment = dict(os.environ, PYTHONPATH=str(tmp_path))
    environment.pop("PYTHONHOME", None)
    program = """
from importlib.resources import files
from pathlib import Path

import corsi
import yaml

from corsi.kernel.assembly import create_run, resume_run
from corsi.kernel.recipe import normalize_recipe
from examples.paper_refinement import checks, gate, task

paper = Path(str(files('examples').joinpath('paper_refinement', 'recipe.yaml')))
assert 'site-packages' in str(corsi.__file__) and 'site-packages' in str(paper)
paper_config = yaml.safe_load(paper.read_text())
paper_config['worker'] = dict(
    client=dict(module='paper_worker', name='PaperWorker'), model_name='offline', provider='test'
)
paper_config['orchestrator']['operators']['filter']['config']['parameters'].update(
    compile_latex=False, cache_dir=str(Path('tex').resolve())
)
paper_config['evaluation']['benchmark']['config'].update(
    fake_judge={}, l1_samples=2, judge_backoff_s=0
)
paper_config['loop']['max_attempts'] = 1
paper_recipe = normalize_recipe(paper_config, base_dir=paper.parent)
assert {stage: paper_recipe.config['orchestrator']['operators'][stage]['name']
        for stage in ('diagnose', 'optimize', 'filter', 'gate')} == {
    'diagnose': 'ArtifactDiagnoser', 'optimize': 'ArtifactPatch',
    'filter': 'TaskFunctionFilter', 'gate': 'TaskFunctionGate',
}
assert paper.with_name('rsi-lab-artifact.yaml').is_file()
assert paper.with_name('seed').joinpath('context', 'KNOWLEDGE.md').is_file()
assert paper.with_name('seed').joinpath('evidence', 'numbers.json').is_file()
functions = (task.diagnosis_input, task.patch_input, checks.check_artifact, gate.admit)
assert all(callable(f) for f in functions)

directory = Path('run')
with create_run(paper_recipe, run_dir=directory) as run:
    result = run.run()
    root, candidate = run.candidates()
    assert result['reason'] == 'attempt_limit' and result['selected_version'] == root['snapshot_id']
    assert candidate['snapshot_id'] != root['snapshot_id']
    assert candidate['status'] == 'rejected_gate' and '"l2": "skipped"' in candidate['reason']
with resume_run(directory) as run:
    assert run.run() == result
"""
    result = subprocess.run(
        [os.environ["CORSI_INSTALLED_PYTHON"], "-c", program],
        cwd=tmp_path, env=environment, capture_output=True, text=True, timeout=120,
    )
    assert result.returncode == 0, result.stderr
