# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Public Experiment CLI over user-owned QA records and a local model substitute."""

import json

import pytest
import yaml

from tests.integration.experiments.test_experiment_output import cli
from tests.run.experiment_profiles import write_experiment_profile
from tests.support.liteagent_http import provider


def _config(tmp_path, name, scoring, splits, *, ensure_ascii=True):
    path = write_experiment_profile(tmp_path / "experiment.yaml", "searchqa")
    config = yaml.safe_load(path.read_text())
    config.update(
        orchestrator=dict(use="evaluation", config={}, operators={}),
        training=None,
    )
    config["loop"]["max_attempts"] = 0
    config["loop"]["concurrency"] = dict(max_operator_calls=1, max_active_workers=1)
    config["benchmark"] = dict(
        use=name, config=dict(source="local", splits={split: f"{split}.jsonl" for split in splits}),
    )
    if name == "searchqa":
        config["benchmark"]["variant"] = scoring.replace("_", "-")
    for split, rows in splits.items():
        (tmp_path / f"{split}.jsonl").write_text(
            "".join(json.dumps(row, ensure_ascii=ensure_ascii) + "\n" for row in rows),
            encoding="utf-8",
        )
    path.write_text(yaml.safe_dump(config), encoding="utf-8")
    return path


def _configure_provider(monkeypatch, model, tmp_path):
    env = tmp_path / "model.env"
    env.touch()
    monkeypatch.setenv("CORSI_MODEL_ENV_FILE", str(env))
    for key, value in (
        ("OPENAI_API_KEY", model["api_key"]),
        ("OPENAI_BASE_URL", model["base_url"]),
        ("MODEL_NAME", model["model_name"]),
        ("WORKER_MODEL_NAME", model["model_name"]),
    ):
        monkeypatch.setenv(key, value)


@pytest.mark.parametrize("ensure_ascii", (False, True), ids=("literal", "escaped"))
def test_musique_test_uses_user_order_and_private_aliases(tmp_path, monkeypatch, ensure_ascii):
    contexts = {
        "z-last": "Context for z-last. A\u2028B",
        "a-first": "Context for a-first.",
    }
    rows = [
        dict(
            id=task_id, question=f"Which number is requested by {task_id}?",
            answer="PRIVATE_ANSWER", answer_aliases=["42"], answerable=True,
            paragraphs=[dict(title="Places", paragraph_text=contexts[task_id])],
            question_decomposition=[dict(question="PRIVATE_DECOMPOSITION")],
        )
        for task_id in ("z-last", "a-first")
    ]
    config = _config(
        tmp_path, "musique", "musique_answer_em_f1", dict(test=rows), ensure_ascii=ensure_ascii,
    )
    output = tmp_path / "output"
    # The HTTP fixture always answers 42. The first alias is deliberately different.
    with provider() as (model, calls):
        _configure_provider(monkeypatch, model, tmp_path)
        cli("prepare", "--config", config, "--output", output, "--offline")
        assert not calls
        (tmp_path / "test.jsonl").unlink()
        result = cli("evaluate", "--resume", "--output", output, "--offline")
        assert result["final_complete"]
        prompts = [
            "\n".join(message["content"] for message in call["messages"] if message["role"]
                == "user")
            for call in calls
        ]
        assert len(prompts) == 2
        assert contexts["z-last"] in prompts[0]
        assert contexts["a-first"] in prompts[1]
        assert all("PRIVATE_" not in prompt for prompt in prompts)
        cli("evaluate", "--resume", "--output", output, "--offline")
        assert len(calls) == 2

    dataset = output / "input/dataset"
    assert "A\u2028B".encode("utf-8") in (dataset / "test.jsonl").read_bytes()
    manifest = json.loads((dataset / "manifest.json").read_text())
    assert manifest["members"] == {"test": ["z-last", "a-first"]}
    assert manifest["scoring"] == "musique_answer_em_f1"
    assert not (dataset / "train.jsonl").exists()
    report = json.loads((output / "reports/report.json").read_text())
    [evaluation] = report["evaluations"]
    assert evaluation["metrics"]["exact_match"] == 1
    assert evaluation["metrics"]["f1"] == 1
    assert "PRIVATE_ANSWER" not in (output / "README.md").read_text()
    [private] = list((output / "run").rglob("harness-answers.json"))
    assert "PRIVATE_ANSWER" in private.read_text()


def test_searchqa_train_executes_with_skillopt_scoring(tmp_path, monkeypatch):
    prompt_prefix = (
        "Answer the question using the supplied context. Return only the short answer.\n"
        "\nContext:\n"
    )
    rows = {
        split: [dict(
            id=f"{split}-id", input=prompt_prefix + f"{split} context.\n\nQuestion"
            f":\nWhat is {split}?",
            answers=["PRIVATE_" + split, "42"],
        )]
        for split in ("train", "val", "test")
    }
    config = _config(tmp_path, "searchqa", "skillopt_hard_f1", rows)
    output = tmp_path / "output"
    with provider() as (model, calls):
        _configure_provider(monkeypatch, model, tmp_path)
        cli("prepare", "--config", config, "--output", output, "--offline")
        result = cli("evaluate", "--resume", "--output", output, "--offline")
        assert result["final_complete"]
        report = json.loads((output / "reports/report.json").read_text())
        cli(
            "evaluate", "--output", output / "run", "--snapshot", report["selected_version"],
            "--split", "train", "--evaluation-id", "train-check",
        )
    assert len(calls) == 2
    assert "test context." in str(calls[0]["messages"])
    assert "train context." in str(calls[1]["messages"])
    assert all("PRIVATE_" not in str(call["messages"]) for call in calls)
    report = cli("report", "--output", output / "run")
    train = next(item for item in report["evaluations"] if item["split"] == "train")
    assert train["metrics"]["hard"] == 1
    assert train["metrics"]["f1"] == 1
    assert "PRIVATE_" not in json.dumps(train)


@pytest.mark.parametrize("source", ("flashrsi_fixed_v1", "flashrsi_prepared_v1"))
def test_retired_experiment_source_is_rejected_before_creating_output(tmp_path, source):
    config = _config(tmp_path, "musique", "musique_answer_em_f1", {})
    value = yaml.safe_load(config.read_text())
    value["benchmark"]["config"]["source"] = source
    value["benchmark"]["config"].pop("splits")
    config.write_text(yaml.safe_dump(value))
    output = tmp_path / "output"
    result = cli("prepare", "--config", config, "--output", output, "--offline", code=2)
    assert any("Historical QA data source retired" in check["reason"]
               for check in result["checks"])
    assert not output.exists()


def test_same_scoring_protocol_does_not_allow_another_datasets_manifest(tmp_path):
    from adapters.benchmarks.nq import data
    from adapters.benchmarks.triviaqa.benchmark import TriviaQA

    source = tmp_path / "test.jsonl"
    row = dict(qid="first", question="An MRQA question?", context="Some context", answers=["42"])
    source.write_text(json.dumps(row) + "\n")
    manifest, payloads = data.build_local({"test": source}, data.SCORING, cancelled=lambda: False)
    destination = tmp_path / "dataset"
    data.write_local_dataset(destination, manifest, payloads)
    assert data.SCORING == TriviaQA.scoring

    config = TriviaQA.resolve_config({"manifest": "dataset/manifest.json"}, base_dir=tmp_path)
    with pytest.raises(ValueError, match="unsupported format or scorer"):
        TriviaQA.prepare(config, None)


def test_duplicate_members_and_replaced_inputs_are_rejected(tmp_path, monkeypatch):
    from hashlib import sha256

    from corsi.run import experiment, experiment_run

    row = dict(qid="first", question="An MRQA question?", context="Some context", answers=["42"])
    config = _config(tmp_path, "nq", "text_em_f1", dict(test=[row, row]))
    output = tmp_path / "output"
    with pytest.raises(ValueError, match="Duplicate QA"):
        experiment.plan_experiment(config, output / "input")

    source = tmp_path / "test.jsonl"
    source.write_text(json.dumps(row) + "\n")
    _configure_provider(monkeypatch, dict(api_key="fixture", base_url="https://example.invalid/v1",
                                         model_name="offline"), tmp_path)
    plan = experiment.validate_experiment(config, output / "input", offline=True)
    assert plan["data_plan"]["inputs"]["test"]["sha256"] == sha256(source.read_bytes()).hexdigest()
    experiment_run._initialize(output, config, plan=plan, evaluate_only=True)
    source.write_text(json.dumps(dict(row, answers=["changed"])) + "\n")
    with pytest.raises(ValueError, match="changed since the experiment was initialized"):
        experiment_run.execute(output, resume=True, prepare_only=True, offline=True)
    assert not (output / "input").exists()


@pytest.mark.parametrize("module", (
    "corsi.adapters.benchmarks.context_qa.nq",
    "corsi.adapters.benchmarks.nq",
))
def test_retired_grader_module_is_rejected_when_wrapped(tmp_path, module):
    from library.algorithms.ace.reflection_grading import ACEReflectionBenchmark

    with pytest.raises((ModuleNotFoundError, ValueError), match="corsi.adapters.benchmarks"):
        ACEReflectionBenchmark.resolve_config(dict(benchmark=dict(
            module=module, name="NaturalQuestions",
            config={"manifest": "dataset/manifest.json"},
        )), base_dir=tmp_path)


def test_opro_uses_local_train_and_test_without_validation(tmp_path, monkeypatch):
    from contextlib import nullcontext
    from dataclasses import replace

    from corsi.agents.registry import HARNESSES
    from corsi.run.native_methods import method_recipe

    monkeypatch.setitem(
        HARNESSES,
        "liteagent",
        replace(
            HARNESSES["liteagent"],
            target="tests.agents.liteagent.local_execution:LocalMethodTarget",
        ),
    )
    monkeypatch.setattr("corsi.run.broker_environment.connection", lambda *_, **__: nullcontext())
    rows = {
        split: [dict(qid=f"{split}-id", question=f"What is the {split} answer?",
                     context=f"Public {split} context.", answers=["42"])]
        for split in ("train", "test")
    }
    path = _config(tmp_path, "nq", "text_em_f1", rows)
    config = yaml.safe_load(path.read_text())
    config["mode"] = "evolution"
    config["agent"]["resources"] = "benchmark-evolution"
    config["agent"]["target"].update(
        container_image="corsi-corsi:latest", enable_file_tools=True, model_only_network=True,
    )
    config["agent"]["worker"].update(execution="process", container_image=None, max_turns=1)
    config["evolution"] = dict(
        strategy="opro", objective="Improve the reusable answer format.", edit_budget=1,
        max_evidence_chars=12000, modules={"instruction": ["prompts/system.md"]},
        editable_components=["prompt"], readonly_components=[],
    )
    config["orchestrator"] = method_recipe("opro")["orchestrator"]
    config["orchestrator"]["config"]["candidate_count"] = 1
    config["loop"]["max_attempts"] = 1
    path.write_text(yaml.safe_dump(config))

    requests = []

    def reply(response):
        messages = str(requests[-1]["messages"])
        if "baseline_texts" in messages:
            assert "Public test context" not in messages
            answer = json.dumps({"prompts/system.md": "OPRO-WINNER: follow the requested format."})
        else:
            answer = "42" if "OPRO-WINNER" in messages else "wrong"
        response["choices"][0]["message"]["content"] = answer

    with provider(transform=reply) as (model, recorded):
        requests = recorded
        _configure_provider(monkeypatch, model, tmp_path)
        baseline = tmp_path / "baseline"
        initial = cli("evaluate", "--config", path, "--output", baseline, "--offline")
        assert initial["final_complete"] and initial["metrics"]["exact_match"] == 0
        output = tmp_path / "output"
        cli("run", "--config", path, "--output", output, "--offline", "--audit-final")
        call_count = len(requests)
        cli("run", "--resume", "--output", output, "--offline", "--audit-final")
        assert len(requests) == call_count
    report = json.loads((output / "reports/report.json").read_text())
    assert [row["split"] for row in report["evaluations"]] == ["train", "train", "test"]
    assert report["selected_evaluation"]["evaluation_id"] == "attempt-0-candidate-0:candidate-train"
    assert report["evaluations"][-1]["snapshot_id"] == report["selected_version"]
