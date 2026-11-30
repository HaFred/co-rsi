# CO-RSI 文档

[中文](README.zh.md) | [English](README.md)

## 教程

- [第一次评测并演进一个 Agent](zh/tutorial/01-first-evolution.md)

## 操作指南

- [为已有 Target 接入问答任务](zh/how-to/add-benchmark.md)
- [接入 Harness](zh/how-to/add-harness.md)
- [配置 RRSI](zh/how-to/configure-rrsi.md)
- [六步并行优化与通用演化树](zh/how-to/tree-exploration.md)
- [安装 CO-RSI](zh/how-to/install.md)
- [查看、恢复和比较已有运行](zh/how-to/manage-runs.md)
- [在 WorkSwarm 中完成 SearchQA 实验](zh/how-to/run-in-workswarm.md)
- [接入新算法：从步骤拆分到配方验证](zh/how-to/add-algorithm.md)
- [开发 Operator：实现、绑定并验证一个阶段策略](zh/how-to/write-operator.md)
- [开发 Orchestrator：组织阶段、结束轮次并验证恢复](zh/how-to/write-orchestrator.md)

## 参考

- [模块与接口参考](zh/reference/README.md)
- [命令行](zh/reference/cli.md)
- [实验配置](zh/reference/experiment-config.md)
- [内置算子](zh/reference/operator-catalog.md)
- [内置编排器](zh/reference/orchestrator-catalog.md)
- [运行报告](zh/reference/run-reports.md)
- [正式支持清单](zh/reference/supported-components.md)

## 原理

- [CO-RSI 架构](zh/explanation/architecture.md)
- [评估、版本比较与结果解释](zh/explanation/evaluation-and-comparison.md)
- [从配方到选中版本](zh/explanation/evolution-process.md)
- [受管执行、提交与恢复](zh/explanation/execution-and-recovery.md)
- [RRSI 演进策略](zh/explanation/rrsi-search.md)

## 案例与研究

- [SearchQA](../examples/searchqa_harness/README.md)
- [Hello World](../examples/hello_world/README.md)
- [论文改进](../examples/paper_refinement/README.md)
- [Ascend C 算子](../examples/cannbench_operator/README.md)
- [研究对照与迁移](../experiments/README.md)
