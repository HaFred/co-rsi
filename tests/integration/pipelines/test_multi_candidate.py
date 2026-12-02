# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""One public Recipe proves independent generation, scoring and crash recovery."""

import json

import pytest

from corsi.kernel.assembly import create_run, resume_run
from corsi.kernel.recipe import normalize_recipe
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore
from corsi.views.reporting import read_report
from pathlib import Path
from types import SimpleNamespace
from tests.integration.pipelines.instruction_playbook_worker import OfflineModel as BaseModel
from tests.integration.pipelines.instruction_scoring import Target as BaseTarget
from tests.support.recipe_components import Usage


@pytest.mark.usefixtures("local_component_checks")
@pytest.mark.parametrize(
    "candidate_train,boundary,duplicates",
    [
        (None, "multi_candidate:generated", False),
        (False, "promotion:committed", False),
        (True, "gate:committed", True),
    ],
    ids=["train-omitted", "train-disabled", "train-enabled-dedup-after-resume"],
)
def test_multi_candidate_applies_gate_policy_and_resumes_per_candidate(
    recipe_config, tmp_path, candidate_train, boundary, duplicates
):
    config = recipe_config
    config["orchestrator"].update(use="multi_candidate", config=dict(candidate_count=3))
    config["orchestrator"]["operators"]["filter"]["config"] = dict(
        required_entries={"prompts/system.md": True},
    )
    config["orchestrator"]["operators"]["gate"]["config"] = dict(strict=True)
    config["orchestrator"]["operators"]["diagnose"] = dict(use="gepa_reflection", config=dict(
        components=dict(instruction=["prompts/system.md"]),
        optimization_object=dict(kind="instruction", paths=["prompts/system.md"]),
    ))
    config["orchestrator"]["operators"]["optimize"] = dict(use="gepa_instruction", config=dict(
        objective="Improve", optimization_object=dict(kind="instruction", paths=["prompts/system.md"]),
    ))
    config["loop"]["max_attempts"] = 2
    if candidate_train is not None:
        config["loop"]["candidate_train"] = candidate_train
    path = "prompts/system.md"
    seed = tmp_path / "seed" / path
    seed.parent.mkdir(parents=True)
    seed.write_text("Keep interfaces")
    config["target"]["include"] = [path]
    config["scope"]["editable"] = [path]
    config["target"]["adapter"] = dict(module=__name__, name="Target")
    config["worker"]["client"] = dict(
        module=__name__, name="DuplicateModel" if duplicates else "Model"
    )
    directory = tmp_path / "run"

    calls_path = directory / "target-calls.jsonl"
    first_train_id = "attempt-0-candidate-0:candidate-train"

    def target_calls():
        return [json.loads(line) for line in calls_path.read_text().splitlines()]

    def candidate_train_reports():
        return [
            row for row in read_report(directory)["evaluations"]
            if row["evaluation_id"].endswith(":candidate-train")
        ]

    def checkpoint(label):
        if label == "multi_candidate:generated":
            assert len(target_calls()) == 2  # baseline Val and parent Train only
        if label == boundary:
            raise RuntimeError("stop batch")

    with create_run(normalize_recipe(config, base_dir=tmp_path), run_dir=directory) as run:
        root_id = run.root_id
        run._kernel.checkpoint = checkpoint
        with pytest.raises(RuntimeError, match="stop batch"):
            run.run()
    committed_train = candidate_train_reports()
    assert [row["evaluation_id"] for row in committed_train] == (
        [first_train_id] if candidate_train else []
    )
    if candidate_train:
        assert committed_train[0]["complete"]
        first_train_call = dict(snapshot=committed_train[0]["snapshot_id"], split="train")
        assert target_calls().count(first_train_call) == 1
    # Use the existing Train-enabled recovery path to verify dedup against
    # persisted candidates and same-round siblings through actual Filter dispatch.
    before = (tmp_path / "model.jsonl").read_text().splitlines()
    assert len(before) == 4  # one shared diagnosis plus three independent mutation calls
    mutation_messages = [json.loads(line) for line in before[1:]]
    assert mutation_messages[0] == mutation_messages[1] == mutation_messages[2]
    payload = json.loads(mutation_messages[0][1]["content"])
    assert payload["optimization_object"]["paths"] == [path]
    with resume_run(directory) as run:
        result = run.run()
        nodes = run.candidates()[1:]
        first = ["promoted", "failed", "promoted"]
        second = (
            ["rejected_filter", "rejected_gate", "rejected_filter"] if duplicates
            else ["rejected_gate"] * 3
        )
        assert [n["status"] for n in nodes] == first + second
        if duplicates:
            assert nodes[3]["reason"] == nodes[5]["reason"] == "duplicate_instruction"
            assert nodes[3]["snapshot_id"] != nodes[0]["snapshot_id"]
            snapshots = run._kernel.snapshots
            assert snapshots.load(nodes[3]["snapshot_id"]).files[path] == (
                snapshots.load(nodes[0]["snapshot_id"]).files[path]
            )
            assert nodes[3]["parent_snapshot_id"] != nodes[0]["parent_snapshot_id"]
            assert nodes[5]["snapshot_id"] == nodes[4]["snapshot_id"]
        assert [n["slot"] for n in nodes] == [0, 1, 2, 0, 1, 2]
        assert all(n["parent_snapshot_id"] == root_id for n in nodes[:3])
        assert all(n["parent_snapshot_id"] == nodes[2]["snapshot_id"] for n in nodes[3:])
        train = candidate_train_reports()
        gated_nodes = [node for node in nodes if node["status"] in ("promoted", "rejected_gate")]
        expected = [
            f'{node["attempt_id"]}:candidate-train' for node in gated_nodes
        ] if candidate_train else []
        assert [row["evaluation_id"] for row in train] == expected
        train_targets = [call["snapshot"] for call in target_calls() if call["split"] == "train"]
        expected_targets = [root_id, nodes[2]["snapshot_id"]]
        if candidate_train:
            expected_targets[1:1] = [nodes[0]["snapshot_id"], nodes[2]["snapshot_id"]]
            expected_targets.extend(
                node["snapshot_id"] for node in nodes[3:] if node["status"] == "rejected_gate"
            )
        assert train_targets == expected_targets
        if candidate_train:
            assert all(row["complete"] and row["conditions"] == train[0]["conditions"] for row in train)
            assert next(row for row in train if row["evaluation_id"] == first_train_id) == committed_train[0]
            assert target_calls().count(first_train_call) == 1
    finished_target_calls = target_calls()
    finished_calls = (tmp_path / "model.jsonl").read_text().splitlines()
    assert len(finished_calls) == 8 and finished_calls[:4] == before
    store = SnapshotStore(directory, FileRules(lambda _: True, "batch-test"))
    assert store.load(result["selected_version"]).files[path].content == b"Check edge cases again"
    with resume_run(directory) as run:
        assert run.run() == result
    assert (tmp_path / "model.jsonl").read_text().splitlines() == finished_calls
    assert target_calls() == finished_target_calls


class Model(BaseModel):
    proposals = {0: "Check edge cases", 2: "Check edge cases again"}

    async def invoke(self, *, messages):
        data = json.loads(messages[1]["content"])
        if "rollout" in data:
            return await super().invoke(messages=messages)
        previous = [json.loads(line) for line in self.log.read_text().splitlines()]
        slot = sum("rollout" not in json.loads(m[1]["content"]) for m in previous)
        operation = dict(
            op="write",
            path="prompts/system.md",
            content=self.proposals.get(slot, f"Strategy {slot}"),
        )
        if slot == 1:
            operation["path"] = "outside.txt"
        with self.log.open("a") as stream:
            stream.write(json.dumps(messages) + "\n")
        return SimpleNamespace(
            content=json.dumps(dict(operations=[operation])),
            usage_metadata=Usage(),
            response_model="offline",
        )


class DuplicateModel(Model):
    proposals = dict(Model.proposals)
    proposals.update({3: "Check edge cases", 5: "Strategy 4"})


class Target(BaseTarget):
    def execute(self, snapshot_id, task, *, timeout):
        path = Path(self.runtime["directory"]) / "witness.json"
        if not path.exists():
            path.write_text(snapshot_id)
        output = super().execute(snapshot_id, task, timeout=timeout)
        # Parent and candidate remain strictly comparable, but the first
        # round's root summary from baseline differs from its updated Val.
        if snapshot_id == path.read_text() and task.split == "val":
            count = len((path.parent / "target-calls.jsonl").read_text().splitlines())
            output["output"] = min(0.9, count / 100)
        return output
