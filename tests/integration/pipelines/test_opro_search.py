# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""OPRO scores complete Scope texts against one frozen Train plan."""

import json

import pytest

from corsi.kernel.assembly import create_run, resume_run
from corsi.kernel.recipe import normalize_recipe
from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore
from corsi.views.reporting import read_report
from tests.integration.pipelines.opro_recipe import GUIDE, PROMPT, opro_recipe

pytestmark = pytest.mark.usefixtures("direct_evaluation")


def test_opro_two_rounds_keep_regressions_and_deliver_earliest_best(recipe_config, tmp_path):
    recipe = normalize_recipe(opro_recipe(recipe_config, tmp_path), base_dir=tmp_path)
    directory = tmp_path / "run"
    with create_run(recipe, run_dir=directory) as run:
        result = run.run()
        nodes = run.candidates()
        assert [node["status"] for node in nodes] == [
            "root", "evaluated", "rejected_filter", "evaluated",
            "evaluated", "rejected_filter", "evaluated",
        ]
        assert {node["parent_node_id"] for node in nodes[1:]} == {"root"}
        assert result["selected_version"] == nodes[3]["snapshot_id"]
        assert result["usage"]["known_tokens"] == 6 * 30
        report = read_report(directory)
        assert report["selected_evaluation"]["evaluation_id"] == "attempt-0-candidate-2:candidate-train"
        assert report["evolution_tree"]["nodes"][0]["score"] == 0.5
        assert report["evolution_tree"]["nodes"][3]["score"] == 1
        assert run.evolution_tree() == report["evolution_tree"]
        evaluations = report["evaluations"]
        assert [row["split"] for row in evaluations] == ["train"] * 5
        assert all(row["complete"] and row["conditions"] == evaluations[0]["conditions"]
                   for row in evaluations)
        assert run.audit(result["selected_version"])["metrics"]["score"] == 1
    assert read_report(directory)["evaluations"][-1]["split"] == "test"
    messages = [json.loads(line) for line in (tmp_path / "model.jsonl").read_text().splitlines()]
    payloads = [json.loads(message[1]["content"]) for message in messages]
    assert payloads[0] == payloads[1] == payloads[2]
    assert payloads[3] == payloads[4] == payloads[5]
    assert payloads[0]["baseline_texts"] == {PROMPT: "Initial", GUIDE: "Guide"}
    assert [row["score"] for row in payloads[0]["history"]] == [0.5]
    assert [row["score"] for row in payloads[3]["history"]] == [0, 0.5, 1]
    assert payloads[3]["history"][0]["texts"] == {PROMPT: "Weaker", GUIDE: "Guide"}
    assert {row["task_id"] for row in payloads[3]["examples"]} == {"train"}
    store = SnapshotStore(directory, FileRules(lambda _: True, "test"))
    chosen = store.load(result["selected_version"])
    assert chosen.files[PROMPT].content == b"Winner"
    assert chosen.files[GUIDE].content == b"New guide"
    with resume_run(directory) as run:
        assert run.run() == result
        assert run.candidates() == nodes

    from corsi.checkpoint.branch import create

    selection = dict(source_run_id=result["run_id"], checkpoint_id="round:1")
    with pytest.raises(ValueError, match="original Scope"):
        create(
            directory, tmp_path / "changed-scope", selection=selection,
            overrides={"scope": {"editable": [PROMPT], "readonly": [GUIDE]}},
        )
    branch_log = tmp_path / "branch-model.jsonl"
    branch_log.write_text("".join(json.dumps(message) + "\n" for message in messages[:3]))
    output = tmp_path / "continued"
    create(
        directory, output,
        selection=selection,
        overrides={"worker": {"client": {"config": {"log": str(branch_log)}}}},
    )
    with resume_run(output) as run:
        assert run.candidates()[1]["status"] == "evaluated"
        branched = run.run()
        assert branched["selected_version"] == result["selected_version"]
        assert branched["selected_evaluation"]["evaluation_id"] == result["selected_evaluation"]["evaluation_id"]
    restarted = json.loads(branch_log.read_text().splitlines()[3])
    assert json.loads(restarted[1]["content"])["history"] == payloads[3]["history"]
