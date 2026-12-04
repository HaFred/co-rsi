# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Single-task-per-split offline Benchmark with private expected output."""

import json

from corsi.contracts.benchmark import accuracy, prepared_benchmark
from corsi.substrate.configuration import fields


class MinimalBenchmark:
    grading_timeout = 5
    retry_safe = True
    grader_id = "minimal-exact-v1"
    runtime_id = "minimal-text-v1"
    no_model = True

    @classmethod
    def resolve_config(cls, config, *, base_dir):
        return fields(config, {})

    @classmethod
    def prepare(cls, config, context):
        answer = context.write_json("private/answer.json", {"expected": "42"})
        return prepared_benchmark(
            tasks=[
                dict(
                    task_id=split,
                    content_id="minimal-" + split,
                    split=split,
                    public_input={"prompt": "Return the answer text."},
                )
                for split in ("train", "val", "test")
            ],
            public_artifacts=[],
            private_artifacts=[answer],
            grader_id=cls.grader_id,
            runtime_id=cls.runtime_id,
            metrics={"score": accuracy("Exact")},
            execution={},
            grading={"answer": answer},
        )

    @classmethod
    def create(cls, prepared, context):
        value = cls()
        reference = prepared["conditions"]["grading"]["answer"]
        value.expected = json.loads(context.read_artifact(reference))["expected"]
        return value

    def grade(self, task, result, *, timeout):
        return {"scores": {"score": float(result["payload"] == self.expected)}, "artifacts": []}
