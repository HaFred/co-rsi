---
id: D-20261105-benchmark-integration
type: D
title: Benchmark 接入设计
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules:
- benchmark-integration
files:
- src/corsi/adapters/benchmarks/registry.py
- src/corsi/adapters/benchmarks/reference_answer.py
- src/corsi/substrate/evaluation/evaluator.py
- src/corsi/substrate/preparation.py
- src/corsi/run/experiment.py
sources:
- id: D-20261109-0949-corsi-qa-benchmarks
  author: longyongliu
  author_email: longyongliu@huawei.com
  git_blob: c42d2e192d97db2f2b36f44c492c22ba299fd226
- id: B_20261126_1821_qa_jsonl_record_boundaries
  author: zhangzhongteng
  author_email: zhangzhongteng1@huawei.com
  git_blob: 1f474c85a36cb1dfda299788821df897338ccb8f
- id: F_20261126_1815_benchmark_dataset_layout
  author: zhangzhongteng
  author_email: zhangzhongteng1@huawei.com
  git_blob: ace5f09b5e1cdad05cb5bdc3ca7d42c2922e5b70
---

# Benchmark 接入设计

Benchmark 将数据或任务定义转成可执行的公开任务，再按自己的协议解释执行输出、生成分数。例如，用户提交 HotpotQA 的 Test JSONL，实验入口选择 HotpotQA 适配器，适配器准备题面与私有答案；Target 作答后，由 HotpotQA 评分。任务怎样排队、失败后是否重试，以及成绩能否用于候选准入，分别由评估层和 Gate 负责。

## 1. 职责与代码组织

本模块维护 Benchmark 的接入方式、数据解释和评分实现。它覆盖多种实现，共享的是准备与判分接口，不要求所有数据集使用同一种题面、评分算法或数据来源。

```text
src/corsi/adapters/benchmarks/
├── registry.py              # Experiment 的公开名称、数据来源和评分绑定
├── reference_answer.py      # 参考答案型任务的准备、身份核验与判分基类
├── pinned_data.py           # 数据摘要、编码及固定数据准备辅助能力
├── hello_world.py          # 内嵌一题的接入自检
├── aime/                   # 数学题数据与判分
├── searchqa/               # 内置来源与用户输入；两种评分协议
├── hotpotqa/               # 各数据集独立维护 data.py、benchmark.py、来源声明
├── nq/                     # NQ 原始记录与评分
├── triviaqa/               # TriviaQA 原始记录与评分
├── musique/                # MuSiQue 原始记录与评分
├── cannbench/              # 官方测量、报告核对及专属运行接入
├── paper/                  # 论文 Judge 与证据处理
└── ace_reflection.py       # 对已有 Benchmark 的评分反馈包装
```

| 协作者 | 拥有的决定 | 与 Benchmark 的交接 |
| --- | --- | --- |
| 实验作者 | 对照成员、顺序、切分与迁移关系 | 提供数据与配方；本地 QA 不替作者重新抽样 |
| Experiment/Recipe 装配 | 选择组件、解析配置、准备与冻结运行输入 | 调用数据准备或适配器准备，保存配置与准备事实 |
| Benchmark | 解释数据、构造任务、定义评分和汇总语义 | 提供公开任务、私有判分资源及条件；返回评分 |
| Target/Harness | 执行候选、返回输出和执行事实 | 只取得执行所需的公开输入与资源 |
| Evaluator/受管执行 | 计划、调用、有限恢复、结果校验与报告 | 调用 `grade`、`aggregate`，保存输出及判分事实 |
| Gate | 根据正式结果决定准入 | 消费评估报告，不由 Benchmark 代做准入决策 |

代码入口：[注册表](../../../../src/corsi/adapters/benchmarks/registry.py)、[适配器协议](../../../../src/corsi/substrate/evaluation/evaluator.py)、[准备数据结构](../../../../src/corsi/substrate/preparation.py)。评估调度仍由 [S-05](../../specs/S-05-evaluation-engine.md)维护；Recipe 初始化与恢复由 [S-11](../../specs/S-11-recipe-assembly.md)维护。

## 2. 两种接入入口

Experiment 通过 `registry.py` 的公开名称选择数据和评分实现。当前注册了 Hello World、AIME、SearchQA、HotpotQA、NQ、TriviaQA 和 MuSiQue。注册项校验数据来源、评分名称和选项，并为生成的 Recipe 提供适配器绑定。更换 Harness 不会自动更换评分协议。

Recipe 也可以直接以 `module`、`name`、`config` 绑定 Benchmark；[Recipe 组件检查](../../../../src/corsi/kernel/recipe.py)负责加载和接口检查。因此上述注册表不是所有 Benchmark 的总清单。CANNBench、论文 Judge 等实现按各自入口装配；它们的专属行为继续由 [CANNBench S-16](../../specs/S-16-cannbench-grading.md)和[论文 S-23](../../specs/S-23-paper-refinement.md)维护。

## 3. 准备结果与事实归属

数据集准备和运行准备是两个交接点。本地 QA 先将原始记录转换为数据集文件及 manifest，随后适配器校验这些文件，生成公开 Task 与私有答案，交给框架保存。`registry.Benchmark.prepare` 与 `BenchmarkAdapter.prepare` 虽然同名，承担的正是这两个不同阶段。

| 对象 | 写入方 | 用途与事实来源 |
| --- | --- | --- |
| 数据集 manifest | 数据集的 `data.py` | 固定成员顺序、评分协议、原始输入摘要和转换后文件摘要 |
| Task | Benchmark 运行准备 | 用 `task_id`、`content_id`、`split` 关联任务，`public_input` 供 Target 执行 |
| 私有判分产物 | Benchmark 经 PreparationContext 写入 | 保存答案与来源；引用带路径和摘要，不放入公开题面 |
| conditions | Benchmark 运行准备 | 声明 grader/runtime 身份、指标、失败分以及执行和判分条件 |
| 评估记录与报告 | 评估层 | 保存实际执行、评分、失败及覆盖率；不是适配器内存对象的替代副本 |

[ReferenceAnswerBenchmark](../../../../src/corsi/adapters/benchmarks/reference_answer.py)复用私有答案的保存、摘要核验、任务身份检查和用量检查。各数据集独立维护输入解释和评分，避免一个公共 QA 分支逐渐承担不同数据集的所有特殊规则。

## 4. 一次本地 HotpotQA Test 运行

用户在 Experiment 中声明 `source: local`、`scoring: hotpot_answer_em_f1` 和 Test 文件。路径相对配置来源解析，规划时固定输入摘要；数据发布前再次核对输入。HotpotQA 将原生 context 转成题面，将 answer 留在私有判分侧。

```mermaid
sequenceDiagram
    participant U as 实验入口
    participant D as HotpotQA 数据准备
    participant B as HotpotQA 适配器
    participant F as 框架准备与评估
    participant T as Target
    U->>D: 校验来源、切分并规划摘要
    U->>D: 准备数据集并核对原始输入摘要
    D-->>U: manifest 与转换后 JSONL
    F->>B: prepare(config, context)
    B->>B: 核验 manifest，分离题面与答案
    B-->>F: tasks、产物引用、conditions
    F->>T: 执行公开 Task
    T-->>F: 输出与执行事实
    F->>B: grade(task, output, timeout)
    B-->>F: scores 与判分产物引用
    F->>B: aggregate(scores)
    B-->>F: 汇总指标
    F->>F: 校验并保存正式报告
```

这里的两个准备步骤可能分属不同运行阶段；完整运行的提交和恢复顺序由框架保证。已发布输入和已完成结果的复用不能通过重新读取用户原始文件来替代。相关调用链见[实验规划](../../../../src/corsi/run/experiment.py)、[实验执行](../../../../src/corsi/run/experiment_run.py)、[HotpotQA 准备与评分](../../../../src/corsi/adapters/benchmarks/hotpotqa/benchmark.py)和[受管评估](../../../../src/corsi/kernel/evaluation/managed.py)。

## 5. 失败与边界

输入格式、重复成员、摘要或评分协议不一致时，在相应准备步骤报错；部分文件写入不代表准备已提交。判分时答案被修改、任务或输出身份不一致，参考答案型适配器报设施错误，不把它解释为普通答错。答错但成功判分则返回协议规定的分数。

Benchmark 声明指标单位、方向、聚合方式与失败分，评估层按固定计划校验完整性和可比性。重试与终止确认、Train/Validation/Test 的反馈可见性均由相邻模块约束；私有资源的声明不等同于操作系统级隔离保证。

## 6. 契约与历史依据

| 文档 | 维护内容 |
| --- | --- |
| [S-24 接入与准备](../../specs/S-24-adapter-preparation.md) | 接入入口、准备接口、运行绑定及判分交接 |
| [S-29 用户问答数据](../../specs/S-29-local-qa-inputs.md) | 本地 QA 来源、成员、切分、评分绑定和失败条件 |
| [相关设计](design.md) | 为什么不隐式替换实验题集，以及旧运行怎样处理 |

本设计承接旧[评估设计](../D-20261105-evaluation/design.md)中的 Benchmark 职责；评估引擎本身未在本轮迁移。旧实现记录的内容去向见上述 N，历史实施和验证结论保留原版本语义。

## 行为契约与经验

- [Benchmark 接入与准备规约](../../specs/S-24-adapter-preparation.md)
- [用户问答数据准备规约](../../specs/S-29-local-qa-inputs.md)


## 输入解释与旧运行兼容

JSONL 只按 LF/CRLF 分行，题面中的 U+2028 等字符属于字符串；准备输入与恢复产物必须使用一致边界。数据集名称相同不证明成员、顺序或评分协议相同，退役的 FlashRSI 固定题池不能自动替换为另一份本地题集。旧绑定按创建运行的版本恢复，报告可读不等于当前版本可继续执行；更换数据或评分需新配置、新运行。当前本地来源及兼容保证见 [S-29](../../specs/S-29-local-qa-inputs.md)。

## 来源与署名

原署名与原文 Git blob 保存在 frontmatter 的 `sources`；可用 `git show <git_blob>` 读取。历史验证不作为本次验证结果。

| 来源 | 原作者 | 原邮箱 |
| --- | --- | --- |
| `D-20261109-0949-corsi-qa-benchmarks` | longyongliu | longyongliu@huawei.com |
| `B_20261126_1821_qa_jsonl_record_boundaries` | zhangzhongteng | zhangzhongteng1@huawei.com |
| `F_20261126_1815_benchmark_dataset_layout` | zhangzhongteng | zhangzhongteng1@huawei.com |
