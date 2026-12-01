---
id: D-20261125-1040-official-harness-integration
title: CO-RSI 官方 Harness 接入与内核源码演进设计
slug: official-harness-integration
stage: active
status: in-development
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
reviewers: []
created: '2026-11-25'
updated: '2026-11-30'
domain: harness
modules:
- src/corsi/agents
- src/corsi/adapters/workers
- src/corsi/run
- src/corsi/substrate/sandbox
related: []
type: D
files:
- src/corsi/agents/registry.py
- src/corsi/run/harness.py
- src/corsi/adapters/targets/harness/agent.py
- src/corsi/adapters/targets/harness/dispatch.py
- src/corsi/adapters/shared/broker_task.py
- src/corsi/adapters/shared/task_entry.py
- src/corsi/agents/codex/runtime/run_agent.py
- src/corsi/agents/jiuwenswarm/runtime/run_agent.py
- src/corsi/agents/node_source.py
---

# CO-RSI 官方 Harness 接入与内核源码演进设计

Harness 通过显式注册把已选候选资源交给指定后端执行。设计统一角色、资源与调用边界，并为能构建官方源码的后端提供独立 Target。现行字段、错误语义与兼容条件统一见 [S_15](../../../specs/corsi/S_15_agent-components.md)。

## 设计目标与取舍

一次评估必须执行指定快照，编辑该快照的 Worker 可以独立选择。框架统一准备任务、派发与回收，后端负责将快照中的资源装配给上游。固定版适用于更改提示词、技能和插件；需要修改内核的后端提供独立源码 Target，以便冻结和核验构建产物。

## 1 角色与资源选择

普通后端注册固定内核 Target 和 Worker。固定 Target 加载快照中的外围资源。Worker 负责委派查询与编辑，提交前由框架独立核对实际文件差异。源码 Target 通过独立注册名显式选择，使用单独绑定的 Worker。Benchmark 始终持有题面和评分，编排及恢复仍由受管运行时负责。

| 文件 | 谁维护 | 用途 |
| --- | --- | --- |
| `resources.yaml` | 后端维护者 | 按类别定义资源上限。固定版与源码版共用，固定版选取适用类别。 |
| `components.yaml` | 实验准备入口 | 记录本次生效的候选类别和路径，供报告及迁移消费。 |
| `agent.yaml` | 使用该文件的后端候选 | 按后端规则选择资源，例如 LiteAgent 的 Prompt、Tool、Skill、Rail 和子 Agent。JiuwenSwarm 历史候选保留显式 Skill 选择。 |

同名类别下才能收窄路径。Recipe Scope 进一步区分可写、只读和不可见文件。框架以实际快照差异执行权限，Filter 用所选后端检查可见资源，完整候选再由后端校验。

### 1.1 Harness 接入目录

每个后端在注册表关联资源声明、初始候选和 Target runner。以下用 Codex 的目标目录说明代码归属，只列接入时需要定位的文件。

```text
src/corsi/
├── agents/
│   ├── registry.py               按公开名称绑定角色、资源与入口
│   └── codex/
│       ├── __init__.py           准备初始候选，校验后端资源
│       ├── resources.yaml        固定版与源码版共用的可修改范围
│       ├── seed/                 初始候选材料，如 AGENTS.md 和 config.toml
│       ├── runner.py             后端 Target 入口，使用本次选定的资源启动 Codex
│       ├── runtime/              随框架部署的后端运行代码，按需拆分
│       │   ├── assembly.py       装配候选资源、私有环境和 SDK 请求
│       │   └── run_agent.py      在受监督的子进程内调用 SDK
│       ├── upstream.json         Codex 所用官方发行的身份信息
│       └── source/               支持源码 Target 时使用
│           └── build.py          从选定的源码构建可执行产物
├── run/harness.py                准备实验资源与 Recipe
└── adapters/
    ├── targets/harness/dispatch.py  选择宿主或容器执行路径
    ├── targets/harness/             容器 Target 任务包装与角色解释
    ├── workers/                     容器 Worker 任务包装与角色解释
    └── shared/task_entry.py         容器内接收框架任务并准备输入
```

例如评估修改过的 Codex 指令时，准备阶段用 `seed/AGENTS.md` 创建初始候选；评估阶段由框架展开选定快照，runner 从该快照装配 `AGENTS.md`。其他模块通过 runner 使用后端；`runtime/run_agent.py` 只负责 Codex 的 SDK 子进程。可选的 process 模块负责父进程的启动与监督。直接调用 SDK 或 CLI 的后端按自身启动方式组织文件。容器适配器解释 Target 与 Worker 操作，把候选资源、工作目录、工具限制及已核验的源码产物交给 runner。框架任务包及角色字段在适配器内消费，后端按收到的执行输入装配上游。[Harness 接入规范](../../../../../src/corsi/agents/AGENTS.md)

## 2 准备、运行与回收

1. `corsi experiment prepare` 按注册项物化种子，验证组件路径并冻结 Scope、角色、环境和 Recipe。直接 Recipe 复用相同的 Target 和资源规则。
2. 评估器将快照编号和公开任务交给 `AgentTarget`。Target 展开快照并创建独立工作目录。公共 dispatch 选择宿主 runner 或 Broker；容器 Task 入口解码请求并准备资源，再交后端 runner 装配上游。
3. runner 消费选中的 Prompt、Skill、插件或源码产物并返回答案、轨迹、用量及错误。可信网关记录实际调用，Benchmark 给分。Worker 的工作区、任务入口和写回独立于 Target。
4. 恢复按冻结 Recipe、调用键、快照和产物身份复用事实。Task 与 Broker 负责截止时间、取消及资源回收。已登记产物缺失时停止恢复并要求找回原产物。

装配、执行与资源检查的入口分别见[配方准备](../../../../../src/corsi/run/harness.py)、[注册表](../../../../../src/corsi/agents/registry.py)、[执行派发](../../../../../src/corsi/adapters/targets/harness/dispatch.py)、[Task 入口](../../../../../src/corsi/adapters/shared/task_entry.py)。

## 3 六个后端必须保留的差异

| 固定注册名 | 候选与上游差异 | 源码 Target |
| --- | --- | --- |
| `liteagent` | 内置 BaseAgent 候选，隔离进程加载快照代码，Chat Completions。 | 候选 runtime 通过 `liteagent` 的 `benchmark-evolution` profile 开放，无独立源码注册。 |
| `codex` | 官方 SDK、独立 HOME、AGENTS.md、Skill 与本地市场插件，Responses。 | `codex-source` 使用 Rust Builder 产生原生可执行文件。 |
| `jiuwenswarm` | 可信 profile、指令与 Skill，Chat Completions SSE。Broker Worker 默认由镜像提供环境，可显式选择 process。 | `jiuwenswarm-source` 发布 Python 源码归档，绑定固定 Core 与依赖。 |
| `dsh` | 官方预编译发行、Cordis 插件与私有 DSH_HOME，Messages。 | `dsh-source` 离线 Node 构建并启动候选运行态。 |
| `pi` | 官方 CLI、显式扩展与私有 PI_CODING_AGENT_DIR，Chat Completions SSE。 | `pi-source` 离线 Node 构建，由固定 Node 启动候选 CLI。 |
| `claude` | 官方 SDK 和 CLI、私有配置目录，显式插件及 Skill，Messages。 | 源码选择在准备时拒绝，支持范围为官方发行。 |

### 3.1 LiteAgent 与 JiuwenSwarm 的资源加载

LiteAgent Target 在隔离进程中加载选定快照的工具、Rail 和子 Agent。Worker 使用自己的种子，在授权工作区编辑候选。这样可以分别更换被评估的 Agent 和负责修改它的 Worker。

JiuwenSwarm 由可信 profile 选择原生运行条件。候选 YAML 可以在资源上限内选择系统指令和原生 Skill。准备阶段冻结所选文件和 profile，执行时核对原生 SDK 实际收到的提示，保证被评分的配置与冻结配置一致。

### 3.2 源码构建与恢复

上游优先使用官方稳定发行。没有稳定标签时使用官方 RC，升级时建立新的冻结基线。四类源码由显式 `corsi agent setup` 准备固定上游和仓外环境。新候选使用 `codex/`、`jiuwenswarm/`、`dsh/` 或 `pi/`，保留上游相对路径、源码增删和可执行位，排除私有状态、依赖及构建缓存。源码和外围资源随同一快照选取。历史 `project/` 路径在读取边界兼容，历史仅含源码的候选继续使用对应外围种子。已声明 Prompt 但缺少外围文件的候选直接失败。构建键关联来源、环境及有效源码身份，Broker 核对发布回执并只读挂载，Task 再核对产物。Pi、DSH 及 JiuwenSwarm 的独立发布身份用于发现挂载产物及回执同时丢失。可核验的已有产物按后端规则补录相应身份或回执。

## 4 验收

使用 Hello World 自检确认安装。使用 SearchQA 的 `corsi evaluate --config`、`--snapshot` 和 `--resume` 验证配方、指定候选和存档复用。从公开注册名与配方开始，检查资源上限、只读隔离和对应角色。固定版至少做一次实际任务，并观察修改后的快照标记到达上游 Prompt 或插件加载点。源码版用基线 A、候选 B 和再次运行 A 区分源码与外围输入，覆盖并发复用、缺失及损坏产物、身份冲突和恢复。Worker 通过实际工作区写回验证 Scope。检查取消、错误回执、用量与清理，分别登记真实 Agent、模型替身、真实供应商和未执行矩阵。跨条件效果比较须冻结数据、评分、预算、模型、工具与外围资源，先证明候选加载，再测收益。实际运行见[公共实施](../../../features/F_20261130_1232_harness-runtime-liteagent.md)。

## 5 设计评审记录

| 日期 | 评审结论与取舍 |
| --- | --- |
| 2026-11-17 | JiuwenSwarm 文本 profile 的独立设计评审要求在配置哈希生成前持久化有效配置，并在最终请求处核对提示，避免只验证中间配置。 |
| 2026-11-18 | 用户确认 JiuwenSwarm 用 YAML 统一声明可演进的资源范围，先开放原生后端已能加载的指令和 Skill。 |
| 2026-11-25 | 用户确认 JiuwenSwarm 接入统一角色与执行流程。新配方冻结 Worker 运行方式，恢复已有运行时沿用其原有执行语义。 |
| 2026-11-26 | 用户确认实施 LiteAgent 候选内核方案。快照提供候选工具、Rail 与子 Agent，宿主负责授权挂载、物理请求计量和写回检查。 |
| 2026-11-30 | 本轮确认每个 Harness 通过统一 runner 装配资源并启动后端，宿主或容器的选择交给框架。固定版与源码版共用资源声明，源码版开放上游项目范围。用户确认容器协议归 adapters，Codex 和 JiuwenSwarm 的子进程入口统一为 run_agent.py，并继续支持已冻结的运行身份。 |

初版官方 Harness 接入方案经用户确认，原记录未注明确认日期。各后端实际采用的上游版本、构建环境和验证结果见对应实施记录。 [LiteAgent](../../../features/F_20261126_1638_miniagent-baseagent.md) · [Codex](../../../features/F_20261125_1040_official-codex-harness.md) · [JiuwenSwarm](../../../features/F_20261125_1745_jiuwenswarm-harness-unification.md) · [DSH](../../../features/F_20261125_1329_official_dsh_harness.md) · [Pi](../../../features/F_20261125_1356_official_pi_harness.md) · [Claude](../../../features/F_20261125_1424_official_claude_harness.md)
