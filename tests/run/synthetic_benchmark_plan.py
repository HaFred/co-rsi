# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Use generated benchmark splits while exercising real experiment preflight."""

from pathlib import Path

from tests.adapters.benchmarks.synthetic_splits import SyntheticBenchmark


def install_synthetic_benchmark(monkeypatch):
    """Use synthetic preparation and declare its actual generated inputs."""
    from corsi.adapters.benchmarks.registry import BENCHMARKS
    from corsi.run import experiment

    monkeypatch.setitem(BENCHMARKS, "searchqa", SyntheticBenchmark(**vars(BENCHMARKS["searchqa"])))
    original = experiment.plan_experiment

    def planned(*args, **kwargs):
        plan = original(*args, **kwargs)
        if plan["resolved"]["config"]["benchmark"]["name"] == "searchqa":
            # SyntheticBenchmark.prepare generates JSONL directly, without a raw cache.
            plan["data_plan"] = dict(benchmark="synthetic", files={})
            plan["generated_resources"] = [plan["generated_resources"][0]] + [
                dict(
                    field=f"evaluation.benchmark.config.{split}",
                    path=str(Path(plan["base_dir"]) / "dataset" / f"{split}.jsonl"),
                    kind="file",
                )
                for split in ("train", "val", "test")
            ]
        return plan

    monkeypatch.setattr(experiment, "plan_experiment", planned)



def synthetic_source_plan(monkeypatch):
    """Declare synthetic generated splits to the real preflight checks."""
    from corsi.run import experiment

    original = experiment.plan_experiment

    def planned(*args, **kwargs):
        plan = original(*args, **kwargs)
        plan["data_plan"] = dict(benchmark="synthetic", cache_key="synthetic", files={})
        plan["generated_resources"] += [
            dict(
                field="evaluation.benchmark.config." + split,
                path=str(Path(plan["base_dir"]) / "dataset" / (split + ".jsonl")),
                kind="file",
            )
            for split in ("train", "val", "test")
        ]
        return plan

    monkeypatch.setattr(experiment, "plan_experiment", planned)
    for key, value in [
        ("OPENAI_API_KEY", "offline-fixture"),
        ("OPENAI_BASE_URL", "https://example.invalid/v1"),
        ("MODEL_NAME", "offline"),
        ("WORKER_MODEL_NAME", "offline"),
    ]:
        monkeypatch.setenv(key, value)
