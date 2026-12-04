# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Judge calibration scripts (design D-14, §5.11 calibration protocol). Run as modules, e.g.

  python -m adapters.benchmarks.paper.judge.calibration.build_iclr_manifest --bench ... --out ...
  python -m adapters.benchmarks.paper.judge.calibration.run_rubric --manifest ... --out ...
  python -m adapters.benchmarks.paper.judge.calibration.run_pairwise --help

ICLR review_iclr_bench data is for internal calibration only (licenses vary per paper; not
redistributed).
"""
