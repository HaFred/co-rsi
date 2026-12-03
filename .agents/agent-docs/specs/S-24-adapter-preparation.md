---
id: S-24-adapter-preparation
type: S
title: Benchmark 接入与准备规约
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules:
- benchmark-integration
files:
- src/corsi/substrate/evaluation/evaluator.py
- src/corsi/substrate/preparation.py
- src/corsi/kernel/recipe.py
- src/corsi/adapters/benchmarks/registry.py
- src/corsi/adapters/benchmarks/reference_answer.py
---


# Benchmark 接入与准备规约

本规约约束 Benchmark 向运行框架提供任务、资源和评分的交接。所属模块见 [D](../designs/D-20261105-benchmark-integration/design.md)。本地问答输入另见 [S-29](S-29-local-qa-inputs.md)，评估计划、恢复和报告规则仍见 [S-05](S-05-evaluation-engine.md)。

## 1. 接入与配置

| 入口 | 输入及保证 | 失败条件 |
| --- | --- | --- |
| Experiment 注册 | 通过公开名称选择注册的数据来源、scoring 和适配器；由注册项校验 options | 未注册名称、来源或评分不符、未知选项报错 |
| Recipe 直接绑定 | `module`、`name`、`config` 定位组件，经组件检查后按规范化配置准备 | 组件不可加载或接口不满足检查时拒绝；不要求先登记 Experiment 名称 |

`normalize_config(config, base_dir=...)` 解释组件配置。适配器声明的输入资源由框架纳入运行准备；数据集自有来源及评分版本随实现维护。协议入口见 [BenchmarkAdapter](../../../src/corsi/substrate/evaluation/evaluator.py)，组件检查见 [recipe.py](../../../src/corsi/kernel/recipe.py)。

## 2. 准备与运行绑定

`prepare(config, context)` 返回可持久化的 `PreparedBenchmark` 结构。`PreparationContext` 提供运行与执行身份、截止时间及产物写入能力；写入路径使用 `public/` 或 `private/` 命名空间，返回引用供准备结果声明。

| 字段 | 含义 | 消费方 |
| --- | --- | --- |
| `schema_version` | 准备结构版本 | 框架准备流程 |
| `tasks` | 任务 ID、内容身份、split、公开输入 | 评估层及 Target |
| `public_artifacts` | 执行可用资源引用 | Target 运行交接 |
| `private_artifacts` | 答案、判分或来源资料引用 | Benchmark 判分侧 |
| `conditions` | 评分与运行身份、指标、失败分及执行/判分条件 | 运行绑定与评估条件校验 |

准备入口只准备运行级任务与资源，不创建 Kernel、不选择算子，也不扩大 Scope。每项的临时环境恢复与清理由评估和受管执行流程负责。

具体类型见 [preparation.py](../../../src/corsi/substrate/preparation.py)。`from_runtime(config, runtime)` 从框架交付的已保存准备事实构造判分实例；实例不能以当前外部数据替换原任务与判分资源。准备提交、中断续接和输入冻结由 [Recipe 规约](S-11-recipe-assembly.md)规定。

| 条款 | 条件 | 保证 | 观察点 |
| --- | --- | --- | --- |
| BI-1 | 将任务交给 Target | 标准答案、隐藏测试及私有判分配置不进入公开输入与可访问的执行资源 | Task 与 Target 资源交接 |
| BI-2 | 恢复已准备运行 | 使用原准备事实，保持任务与评分条件身份 | 保存的 runtime、产物摘要与绑定 |
| BI-3 | 形成评分 | 指标名称、单位、优化方向、聚合和失败分由 Benchmark 声明 | conditions 与评估报告 |
| BI-4 | 返回判分证据 | artifacts 留在判分侧；可选 public_feedback 由适配器显式脱敏，不自动复制日志 | `grade` 返回值与反馈投影 |

## 3. 判分与失败

`grade(task, output, timeout=...)` 返回指标字典，或带 `scores`、`artifacts` 及可选 `public_feedback` 的对象。`aggregate(scores)` 按声明的语义汇总，Evaluator 负责固定计划、检查指标和保存报告。评分超时、设施故障及任务失败的分类沿用评估协议；低分本身不是重试请求。

参考答案型实现还有以下明确检查，其他 Benchmark 的专属要求不能从该基类推定：

| 条件 | ReferenceAnswerBenchmark 行为 |
| --- | --- |
| 私有答案摘要改变，或任务 content_id/split 不符 | 抛出 fatal AdapterError |
| 输出 task_id/content_id/repetition 不符 | 拒绝将输出归入该任务 |
| 执行未完成，或不满足外部用量完成/可信超时恢复条件 | 报错，不作为正常答错评分 |
| answer 非文本，Token 非非负整数或与输入/输出 Token 合计不符 | 报错 |
| 合法输出与答案不同 | 按数据集评分协议返回分数 |

这些检查由 [reference_answer.py](../../../src/corsi/adapters/benchmarks/reference_answer.py)实现。评估恢复次数、结束确认、失败计分和 Gate 可用性由 [S-05](S-05-evaluation-engine.md)负责，本规约不另设一套恢复规则。

## 4. 验证入口

| 条款/交接 | 测试入口 | 预期观察 |
| --- | --- | --- |
| 注册绑定 | [test_benchmark_binding.py](../../../tests/run/test_benchmark_binding.py) | 同一数据选择下 baseline 与 evolution 保持评分及 Target 条件 |
| BI-1 与参考答案检查 | [test_private_grading.py](../../../tests/adapters/benchmarks/harness/test_private_grading.py) | 公开题面不含答案；篡改私有答案和重复内容被拒绝 |
| BI-2 的框架承接 | [test_recipe_preparation.py](../../../tests/integration/recovery/test_recipe_preparation.py) | 准备提交中断后保留可复用的完整结果 |

这里列出契约的检查入口，不累计历次运行成绩。
