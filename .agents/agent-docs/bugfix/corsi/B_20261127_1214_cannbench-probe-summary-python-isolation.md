---
id: B_20261127_1214_cannbench-probe-summary-python-isolation
title: CANNBench 探针汇总器隔离继承的 Python 模块路径
type: B
author: zhangzhongteng
created: '2026-11-27'
updated: '2026-11-27'
modules:
- src/corsi/adapters/benchmarks/cannbench
files:
- src/corsi/adapters/benchmarks/cannbench/profiling.py
- tests/integration/pipelines/test_cannbench_product.py
designs: []
design_note: 恢复现有探针汇总行为，沿用既有测量协议。
author_email: zhangzhongteng1@huawei.com
---

# CANNBench 探针汇总器隔离继承的 Python 模块路径

CANNBench 单用例探针运行 `run_evaluation.sh` 后，汇总器用验证端的 `python3` 读取评分报告。监督进程的 `PYTHONPATH` 包含调用方的模块搜索路径。macOS 上，调用方 Python 3.13 的标准库路径进入验证端 Python 3.9 的搜索路径时，汇总器导入 `io` 失败并退出。探针返回 `probe_summary_unavailable`，实现阶段缺少最终源码的正确性回执，尝试终态为 `failed`。

排查时先看 Optimize 调用的 `profiling-probe-*.json`。如果响应同时含有 `build_status: passed` 和 `reason: probe_summary_unavailable`，检查汇总命令的退出状态、stderr、实际解释器与继承的 `PYTHONPATH`。本次观察到 `ImportError: cannot import name 'text_encoding' from 'io'`。

在本地和 SSH 共用的汇总命令中使用 `python3 -I`。汇总器只依赖标准库，隔离模式排除调用方 Python 环境变量和用户包目录。对退出非零的汇总器继续报告不可用，避免在缺少测量和正确性证据时生成交付回执。

通过 `tests/integration/pipelines/test_cannbench_product.py::test_generic_loop_accepts_rejects_and_resumes_without_replaying_diagnosis` 复验。该用例执行真实探针和汇总入口，评分脚本使用本地替身，检查最终源码回执、晋升及拒绝、恢复复用诊断。真实 NPU 和远程验证机需要对应环境复验。
