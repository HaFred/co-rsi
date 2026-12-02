# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Generated Train, Val and Test members for assembly scenarios."""

import hashlib
import json
from pathlib import Path

from corsi.adapters.benchmarks.registry import Benchmark


class SyntheticBenchmark(Benchmark):
    def prepare(self, destination, cache, options, *, offline, cancelled):
        root = Path(destination)
        root.mkdir()
        checksums = {}
        for split in ("train", "val", "test"):
            rows = [
                dict(
                    task_id=f"{split}-{i}",
                    group=f"{split}-family-{i}",
                    prompt=f"{split.upper()}_QUESTION_{i}: Reply with the required exact format.",
                    expected="42",
                    grading="exact",
                )
                for i in range(options["counts"][split])
            ]
            path = root / f"{split}.jsonl"
            path.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")
            checksums[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
        (root / "manifest.json").write_text(json.dumps(dict(sha256=checksums)), encoding="utf-8")

    def adapter(self, options):
        return dict(
            module="corsi.adapters.benchmarks.reference_answer",
            name="ReferenceAnswerBenchmark",
            config={split: f"dataset/{split}.jsonl" for split in ("train", "val", "test")},
        )



class LocalMethodBenchmark(SyntheticBenchmark):
    """Tiny generated protocol fixtures, independent of production fixed pools."""

    def validate(self, config):
        if any(type(n) is not int or n < 1 for n in config["counts"].values()):
            raise ValueError("Synthetic method fixtures require positive splits")

    def data_plan(self, config, *, cancelled=lambda: False):
        # SyntheticBenchmark.prepare generates members from counts, not the local files.
        return dict(benchmark="synthetic", cache_key="synthetic", files={})
