# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""AHE editor delivery and resource validation at the Experiment entry."""

import json
import os
import shutil
import sys
from contextlib import ExitStack

import pytest
import yaml

from corsi.run.experiment_run import execute
from corsi.run.resource_transfer import selected_resources
from tests.integration.experiments.liteagent_search_fixtures import offline_scene as offline_scene
from tests.run.experiment_configurations import configuration, write_single_config
from tests.support.liteagent_http import provider

MARKER = "REUSABLE_METHOD_RULE"


@pytest.mark.parametrize("profile", ["process", "container"])
@pytest.mark.usefixtures("offline_scene")
def test_ahe_external_editor_manifest_resource_guard_final_and_resume(
    tmp_path, monkeypatch, profile
):
    log = tmp_path / "editor-calls.jsonl"
    script = """import json,sys
from pathlib import Path
workspace,prompt,log=map(Path,sys.argv[1:])
text=prompt.read_text()
assert all(marker not in text for marker in ('VAL_QUESTION_', 'TEST_QUESTION_', 'GATE\
_QUESTION_', 'SEALED_QUESTION_'))
with log.open('a') as stream: stream.write('edited\\n')
(workspace/'prompts/system.md').write_text('Use a reusable strategy. REUSABLE_METHOD_RULE')
print('<MANIFEST>'+json.dumps(dict(failure_evidence=['train-0'],root_cause='instruction unclear',
 targeted_fix='reusable correction',changes=[dict(path='prompts/system.md',fix_tasks=\
['train-0'],risk_tasks=[])]))+'</MANIFEST>')
"""
    image = os.environ.get("CORSI_SANDBOX_TEST_IMAGE")
    if profile == "container" and not image:
        pytest.skip("Select a local image containing the container Python")
    command = "/opt/corsi-env/bin/python" if profile == "container" else sys.executable
    log_path = "{state_dir}/fixture-calls" if profile == "container" else str(log)
    config = tmp_path / "method.yaml"
    write_single_config(
        config,
        configuration(
            benchmark="searchqa",
            method="component",
            mode="evolution",
            harness="liteagent",
            dataset="sampled",
            overrides=dict(
                benchmark=dict(config=dict(counts=dict(train=1, val=1, test=1))),
                training=None,
                loop=dict(max_attempts=1),
                agent=dict(target=dict(max_turns=1, max_tokens=256)),
                evolution=dict(
                    strategy="ahe",
                    editable_components=["prompt"],
                    readonly_components=[],
                    modules=dict(instruction=["prompts/system.md"]),
                ),
                orchestrator=dict(config=dict(max_steps=1, use_debugger=False),
                    operators=dict(optimize=dict(
                    use="ahe_agentic_mutator",
                    config=dict(timeout=40, agent=dict(
                        backend="command",
                        command=command,
                        args=["-c", script, "{workspace}", "{prompt_file}", log_path],
                    )),
                ))),
            ),
        ),
    )
    requests = []

    def reply(response):
        response["choices"][0]["message"]["content"] = (
            "42" if MARKER in str(requests[-1]["messages"]) else "wrong"
        )

    root = tmp_path / "experiment"
    with ExitStack() as stack:
        llm, recorded = stack.enter_context(provider(transform=reply))
        requests = recorded
        for key, value in dict(
            OPENAI_API_KEY=llm["api_key"],
            OPENAI_BASE_URL=llm["base_url"],
            MODEL_NAME="target-test",
            WORKER_MODEL_NAME="worker-test",
        ).items():
            monkeypatch.setenv(key, value)
        if profile == "container":
            from corsi.substrate.sandbox.experiment_broker import ExperimentBroker
            from tests.support.sandbox_broker import SECRET, service

            assert shutil.which(command) is None
            with pytest.raises(ValueError, match="external Agent executable unavailable"):
                execute(tmp_path / "process", config=config, offline=True, audit_final=True)
            assert not requests
            assert not (tmp_path / "process/run/archive.jsonl").exists()
            document = yaml.safe_load(config.read_bytes())
            document["orchestrator"]["operators"]["optimize"]["config"]["sandbox"] = dict(
                profile="container", image=image, gateway_ref="container-editor"
            )
            config.write_text(yaml.safe_dump(document))
            broker = ExperimentBroker(
                tmp_path / "broker", SECRET,
                {"container-editor": dict(
                    llm=dict(llm, model_name="container-editor"), max_calls=1, timeout=5,
                )},
                [image],
            )
            auth = tmp_path / "broker-auth"
            auth.write_text(SECRET)
            monkeypatch.setenv("CORSI_BROKER_URL", stack.enter_context(service(broker)))
            monkeypatch.setenv("CORSI_BROKER_SECRET_FILE", str(auth))

        result, code = execute(root, config=config, offline=True, audit_final=True)
        assert code == 0 and result["final_complete"] and result["metrics"]["correct"] == 1
        assert (
            result["usage"]["incomplete_usage"] > 0 and result["usage"]["unknown_call_counts"] > 0
        )
        if profile == "container":
            receipts = list((root / "run").glob("executions/*/artifacts/agentic-sandbox.json"))
            assert len(receipts) == 1
            receipt = json.loads(receipts[0].read_bytes())
            assert receipt["execution_id"].endswith(":edit")
            assert receipt["cleanup_confirmed"] and receipt["result"]["exit_code"] == 0
        else:
            assert log.read_text().splitlines() == ["edited"]
        prepared = yaml.safe_load((root / "input/recipe.yaml").read_bytes())
        optimize = prepared["orchestrator"]["operators"]["optimize"]
        assert optimize["config"]["timeout"] == 40
        assert optimize["config"]["agent"]["command"] == command
        assert "命令编辑器：command" in (root / "README.md").read_text()
        count = len(requests)
        execute(root, resume=True, audit_final=True)
        assert len(requests) == count
        if profile == "container":
            assert list((root / "run").glob("executions/*/artifacts"
            "/agentic-sandbox.json")) == receipts
        else:
            assert log.read_text().splitlines() == ["edited"]
            assert "用量记录不完整" in (root / "README.md").read_text()


@pytest.mark.parametrize("resource", ["prompt_skill", "new_rail"])
@pytest.mark.usefixtures("offline_scene")
def test_builtin_ahe_edits_two_resources_with_metered_tool_calls_and_resume(
    tmp_path, monkeypatch, resource
):
    workers = []
    requests = []
    if resource == "prompt_skill":
        edits = {
            "prompts/system.md": "Reusable guidance " + MARKER,
            "skills/main/SKILL.md": "---\nname: main\ndescription"
            ": Reusable guidance\n---\n" + MARKER,
        }
        categories = ["prompt", "skill"]
    else:
        edits = {
            "rails/learned.py": (
                "from openjiuwen.core.single_agent.rail.base import AgentRail\n"
                "class Rail(AgentRail):\n"
                "    async def before_model_call(self, ctx):\n"
                f"        ctx.inputs.messages.append({{'role': 'user', 'content': {MARKER!r}}})\n"
            ),
            "agent.yaml": yaml.safe_dump(
                dict(
                    prompts=dict(system="prompts/system.md"),
                    tools=["shell"],
                    skills=["main"],
                    rails=["learned"],
                    sub_agents=[],
                )
            ),
        }
        categories = ["code", "config"]
    manifest = dict(
        failure_evidence=["train-0"],
        root_cause="missing reusable guidance",
        targeted_fix="instruction and skill guidance",
        changes=[dict(path=p, fix_tasks=["train-0"], risk_tasks=[]) for p in edits],
    )

    def reply(response):
        request = requests[-1]
        text = str(request["messages"])
        choice = response["choices"][0]
        if request["model"] == "worker-test":
            workers.append(request)
            private_markers = ("VAL_QUESTION_", "TEST_QUESTION_", "GATE_QUESTION_",
                "SEALED_QUESTION_")
            assert all(marker not in text for marker in private_markers)
            assert "worker-test" == request["model"]
            if not any(m["role"] == "tool" for m in request["messages"]):
                choice["message"] = dict(
                    role="assistant",
                    content=None,
                    tool_calls=[
                        dict(
                            id="write-" + str(i),
                            type="function",
                            function=dict(
                                name="write_file",
                                arguments=json.dumps(dict(path=p, content=content)),
                            ),
                        )
                        for i, (p, content) in enumerate(edits.items())
                    ],
                )
                choice["finish_reason"] = "tool_calls"
            else:
                choice["message"]["content"] = "<MANIFEST>" + json.dumps(manifest) + "</MANIFEST>"
        else:
            choice["message"]["content"] = "42" if MARKER in text else "wrong"

    config = tmp_path / "builtin-ahe.yaml"
    config.write_text(
        yaml.safe_dump(
            configuration(
                benchmark="searchqa",
                method="ahe",
                mode="evolution",
                harness="liteagent",
                dataset="sampled",
                overrides=dict(
                    benchmark=dict(config=dict(counts=dict(train=1, val=1, test=1))),
                    agent=dict(
                        target=dict(max_turns=1, max_tokens=256),
                        worker=dict(
                            execution="process",
                            container_image=None,
                            max_turns=1,
                            max_tokens=4096,
                            upstream_stream=True,
                            **(
                                dict(edit_max_turns=4, edit_timeout=80)
                                if resource == "new_rail"
                                else {}
                            ),
                        ),
                    ),
                    loop=dict(max_attempts=1),
                    orchestrator=dict(config=dict(max_steps=1, use_debugger=False)),
                ),
            )
        )
    )
    if resource == "prompt_skill":
        document = yaml.safe_load(config.read_text())
        document["orchestrator"]["operators"] = {"filter": {"use": "resource_guard"}}
        config.write_text(yaml.safe_dump(document))
    root = tmp_path / "builtin-ahe"
    write_single_config(config, yaml.safe_load(config.read_text()))
    with provider(transform=reply) as (llm, recorded):
        requests = recorded
        for key, value in dict(
            OPENAI_API_KEY=llm["api_key"],
            OPENAI_BASE_URL=llm["base_url"],
            MODEL_NAME="target-test",
            WORKER_MODEL_NAME="worker-test",
        ).items():
            monkeypatch.setenv(key, value)
        result, code = execute(root, config=config, offline=True, audit_final=True)
        assert code == 0 and result["final_complete"] and result["metrics"]["correct"] == 1
        assert len(workers) == 2
        recipe = yaml.safe_load((root / "input/recipe.yaml").read_bytes())
        worker = recipe["worker"]["client"]["config"]
        assert worker["backend"] == "liteagent"
        assert worker["max_turns"] == 1
        assert (worker["edit_max_turns"], worker["edit_timeout"]) == (
            (4, 80) if resource == "new_rail" else (30, 1200)
        )
        # The regular AHE controller stops at its target score.
        # This records two Train grades, one Test grade and two editor turns.
        assert result["usage"]["incomplete_usage"] == result["usage"]["unmetered"] == 3
        assert result["usage"]["known_calls"] == len(requests) == 5
        assert result["usage"]["unknown_call_counts"] == 3
        report = json.loads((root / "reports/report.json").read_bytes())
        assert report["operators"]["filter"]["name"] == (
            "ResourceGuard" if resource == "prompt_skill" else "AHEManifestFilter"
        )
        assert report["fixed_operator_stages"] == ["gate"]
        _, files, _ = selected_resources(root / "run", categories)
        for path, content in edits.items():
            assert files[path].content == content.encode()
        groups = json.loads((root / "reports/evolution.json").read_text())["cost_groups"]
        assert groups["worker_optimize"]["known_calls"] == 2
        assert sum(g["known_calls"] for g in groups.values()) == report["usage"]["known_calls"]
        assert not list((root / "run").rglob("artifacts/agentic-usage.json"))
        count = len(requests)
        restored, code = execute(root, resume=True, audit_final=True)
        assert code == 0 and restored["metrics"] == result["metrics"] and len(requests) == count
        if resource == "new_rail":
            frozen = json.loads((root / "reports/experiment.json").read_bytes())["experiment"][
                "config"
            ]
            frozen.update(
                mode="transfer", transfer_from=str(root / "run"), transfer_resources=categories
            )
            frozen["orchestrator"] = dict(use="evaluation", config={}, operators={})
            frozen["loop"]["max_attempts"] = 0
            path = tmp_path / "rail-transfer.yaml"
            write_single_config(path, frozen)
            transferred = tmp_path / "rail-transfer"
            measured, code = execute(transferred, config=path, offline=True, evaluate_only=True)
            assert code == 0 and measured["metrics"]["correct"] == 1
            assert len(workers) == 2
            assert (transferred / "input/source/rails/learned.py").read_bytes() == edits[
                "rails/learned.py"
            ].encode()
