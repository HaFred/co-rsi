---
id: F_20261130_1232_harness-runtime-liteagent
title: Harness 跨后端执行与资源迁移实施记录
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
created: '2026-11-30'
updated: '2026-11-30'
status: in-development
designs:
- D-20261125-1040-official-harness-integration
modules:
- src/corsi/agents
- src/corsi/adapters
- src/corsi/run
- src/corsi/substrate/sandbox
- tests
files:
- src/corsi/agents/registry.py
- src/corsi/agents/components.py
- src/corsi/adapters/targets/harness/dispatch.py
- src/corsi/adapters/shared/task_entry.py
- src/corsi/adapters/shared/broker_task.py
- src/corsi/substrate/sandbox/experiment_broker.py
- src/corsi/adapters/targets/harness/source.py
- tests/AGENTS.md
---

# Harness 跨后端执行与资源迁移实施记录

## 交付范围

本篇记录公共注册、资源装配、任务派发和跨后端验证。各后端的发行版本、外围资源与历史验收见 [LiteAgent](F_20261126_1638_miniagent-baseagent.md) · [Codex](F_20261125_1040_official-codex-harness.md) · [JiuwenSwarm](F_20261125_1745_jiuwenswarm-harness-unification.md) · [DSH](F_20261125_1329_official_dsh_harness.md) · [Pi](F_20261125_1356_official_pi_harness.md) · [Claude](F_20261125_1424_official_claude_harness.md)。

Sandbox 与 Broker 的环境、网络和生命周期由其[独立实施记录](F_20261114_1737_broker-sandbox.md)维护。后端环境通过[受管环境](F_20261119_1946_managed-harness-environment.md)的 setup、load 和 check 使用。Experiment 绑定资源、任务和 Worker，RSI Lab 与狼人杀通过各自入口消费 Harness，见 [S_15 的交界](../specs/corsi/S_15_agent-components.md#相邻模块契约)。

## 实现与依据

框架派发层根据运行条件调用宿主 runner 或 Broker。Task 入口共用请求读取和文件展开。后端保留各自的运行参数、资源装配和上游 SDK 或 CLI。六个固定后端保留 Target 和 Worker，四个源码后端保留 Target。

每个后端在一份 `resources.yaml` 维护资源类别。固定版注册项选择适用类别，源码版与固定版使用同一清单。准备候选时生成生效的 `components.yaml`。源码候选把上游源码和自己的外围材料交给同一次调用。历史仅含源码的候选继续使用后端原有的种子外围材料。

Codex 从同一个运行时装配启动官方 SDK。Rust 产物缓存绑定构建身份、相对路径和文件内容。游戏玩家持有自己的原生 SDK thread 和纯文本工具策略。LiteAgent 统一采用 Chat Completions，旧 `auto` 选项按 Chat Completions 处理。新运行使用 `liteagent`。继续执行冻结为旧实现的运行时，应使用归档记录的 CO-RSI 版本和镜像。

独立 Codex Apache 许可原文迁入根第三方声明，保留原上游 NOTICE 和版权归属。旧实验片段移入配置目录或测试 fixture，当前公开 Experiment 使用单文件配置。

## 验证结果

### 原有断言与替代覆盖

| 原有断言 | 当前承接 |
| --- | --- |
| 原生 Codex 多轮历史、工具限制与取消 | 狼人杀直接执行原 SDK thread 用例，保留请求和进程断言。 |
| Codex 产物并发复用、损坏和缺失拒绝 | 源码测试用两份 Rust 文件及不同字典顺序验证原有断言，保留真实 Rust 小型工程验收。 |
| LiteAgent 工具结果与调用 ID | Chat Completions 用例在 Rail 复制消息前后核对请求中的工具调用及结果配对、真实用量。 |
| LiteAgent 独有 Responses 流程 | 新入口验证拒绝 Responses。共享 Responses 的事件、工具、终态、计量和取消通过 Codex 与共享网关用例验证。 |
| 源码 Target 运行实际候选 | 各运行入口继续核对源码标记，并在同一请求或运行轨迹中核对候选 Prompt。 |
| 旧夹具迁移 | 多资源 Docker 用例通过现有夹具构造器创建 v3 Experiment，保留候选选择、资源迁移、用量和恢复断言。 |

### 验证环境与结果

- 定向比较使用 Python 3.13.18、pytest 9.2.0、Codex SDK 0.172.0 和本地模型替身。Codex 基线 32 通过、15 跳过，9.41 秒。第一次候选比较同为 32 通过、15 跳过，9.49 秒。此比较未测得节省，比较发生在后续公共和 LiteAgent 变更之前。
- 宿主与容器入口见[测试规范](../../../tests/AGENTS.md)。执行报告留在工作树 `.cache/validation/`。
- 当前契约见 [Agent 组件规约](../specs/corsi/S_15_agent-components.md)。

### 分批对照

同一 Python 环境、同一批用例先跑基线再跑候选。完整 pytest 当时也在本机运行。秒级小差异仅记录实测。

| 批次 | 基线 | 候选 | 证据范围 |
| --- | ---: | ---: | --- |
| Codex | 9.83 秒 | 9.81 秒 | 32 通过、2 跳过 |
| 公共与 Claude | 0.28 秒 | 0.25 秒 | 4 通过，公共 Target 与 Claude 源码角色拒绝 |
| LiteAgent | 31.93 秒 | 24.79 秒 | 14 通过。子断言从 34 变为 27，随旧专属 Responses 行为退役，时间差含协议范围变化 |
| JiuwenSwarm | 0.26 秒 | 0.26 秒 | 12 通过，源码注册、发布和宿主替身 |
| DSH/Pi | 0.17 秒 | 0.15 秒 | 2 通过，共享 Node 发布回执 |
| 收尾 | 0.24 秒 | 0.23 秒 | 5 通过，注册和资源选择 |

### 容器、安装和最终定向复测

- 固定 Codex、LiteAgent、JiuwenSwarm、DSH、Pi、Claude 均在本机可用镜像中启动真实 Agent，模型请求由本地替身应答。容器矩阵 44 通过、1 失败、11 跳过。Pi 失败来自选用的镜像缺少用例探针 `/usr/bin/pi`，含探针镜像的复测及 Codex/LiteAgent 联合演进、候选运行时代码和工具加载共 4 通过。JiuwenSwarm 的公开运行恢复和 Skill 路径在重新安装候选后共 3 通过。
- 最新共享 Responses、Codex SDK thread、源码桥接和 LiteAgent 用例共 84 通过、2 跳过。Codex 单独容器用例以构建替身产物为入口，在真实 SDK 的请求中看到选中候选的两个标记，1 通过。
- 仓外 wheel 测试 2 通过，RSI Lab 前端测试 25 通过。wheel 包含六份后端资源清单。根许可证原字节一致，Codex 独立许可证原字节在统一声明中出现一次。
- 首轮验收时本机尚未准备四种官方源码环境。当时的小型 Rust 工程与构建替身证据只支撑各自覆盖的路径。返修阶段补齐了下文的官方源码验收。
- 共享 Node 的并发复用、发布回执恢复和构建容器回收由公共 Node 发布用例与 DSH 原生验收承接。Pi 用例验证自身候选事件循环、选中 Prompt 和固定安装依赖装配。

### 完整 Python 测试

在已安装候选的临时 Python 3.13.18 环境执行 `uv run --offline --no-sync python -m pytest tests`。收集 3321 项。3132 通过、8 失败、181 跳过，pytest 用时 2660.09 秒，墙钟 2660.88 秒（44 分 21 秒），超过本地 15 分钟目标。测试输出见工作树 `.cache/validation/harness-full-pytest.log`。全量期间另有单独的定向对照与可选环境验收。

8 项失败在 `e79e6b48` 的干净副本中逐项复现。CANNBench 产品循环 1 项，RRSI 初始化 5 项，RSI Lab Harness 模板 1 项，内容过滤恢复 1 项。对照记录为 `harness-cannbench-base.log`、`harness-rrsi-initialization-comparison.log` 和 `harness-rsi-and-outcome-comparison.log`。基线测试文件中已移除模块的导入原先会阻断收集，适配后的多资源 Docker 文件单独运行 6 通过，保留端到端断言。

全量开始后修订了源码入口的 Prompt 绑定、共享源码派发、Responses 旧 Worker 分支和 Pi 的断言归属。最后候选对这些路径做了定向复测。全量的计数和耗时对应本次实际运行，该结果属于此前候选。

### 返修与官方源码验收

公共 Task 入口读取并移除请求文件，解码候选、准备资源和工作目录，再将题目及相关路径交给 JiuwenSwarm。JiuwenSwarm 负责镜像身份、profile、模型网关和运行环境校验。Worker 编辑仍在导出工作区执行，Target 的候选资源随 Task 回收。定向测试 15 通过。最终候选的真实容器 Worker 能更新已有文件和写入新文件，源码 Target 按 A/B/A 运行并证明上一份候选未污染基线。

| 官方源码 Target | 原生测试结果 | 可观测证据 |
| --- | --- | --- |
| Codex | 1 通过，737.13 秒 | ARM64 从锁定 Rust 源码构建基线和两份修改候选。基线请求无标记，候选源码标记和 Prompt 同时进入原生 SDK 请求。并发调用和恢复复用同产物，缺失产物时拒绝恢复。 |
| JiuwenSwarm | 含真实 Worker 编辑共 2 通过，98.43 秒 | 使用镜像内官方固定 Python 源码准备原生环境。重复基线与候选各加载对应源码和 Prompt，工作目录及容器清理通过。 |
| DSH | 1 通过，162.57 秒 | 官方固定 TypeScript 运行态在同一次请求中呈现工具结果的源码标记和候选 Prompt，并验证缓存及恢复。 |
| Pi | 1 通过，28.45 秒 | 官方固定 TypeScript 的事件轨迹呈现源码标记，该候选的 Prompt 进入同一次运行的模型请求，基线与候选产物摘要不同。 |

模型请求由本地替身应答。`.cache/validation/` 包含 `harness-codex-official-source.xml`、`harness-jiuwen-finish.xml`、`harness-dsh-official-source.xml`、`harness-pi-official-source.xml`，以及对应来源回执、快照和运行输出。

### 调整后的全量验证范围

用户取消最终候选的全量重跑要求。已停止通过正常入口运行的 pytest，墙钟 1639.01 秒（27 分 19 秒），停止时 1080 通过、1 失败、84 跳过，退出码 2。测试未走完整个收集范围。已出现的失败为此前在基线确认的 CANNBench 用例。中断日志见工作树 `.cache/validation/harness-repair-full-pytest.log`。此前完整运行的 44 分 21 秒超过 15 分钟目标 29 分 21 秒。最终候选的完整通过、失败和跳过统计未测，基线复现与剩余矩阵未重复执行。

`.cache/validation/harness-repair-frozen.patch` 保存本次完成定向验证的候选，基准是 `e79e6b48`。交付补丁附带本节证据记录。

## 后续修订

### 追加变更 #2

Codex 固定版及源码版容器注册改为从 runner 启动，公共 Task 入口负责准备目录与候选，再由 Codex SDK 执行。四种源码版的注册类已合入各自的 runner 文件。LiteAgent 的隔离子进程与中断轨迹分别移入 runtime/process.py 和 runtime/audit.py，子进程以 runner.py 为脚本入口，框架容器入口复用公共任务准备。公开 AgentResult 导出及 Worker 读写接口保留。Chat Completions 实现从 LiteAgent 私有 profile 移到框架 sandbox，原独立部署继续使用同一个实现。

宿主 LiteAgent 的搜索和抓取工具从调用方注入的配置直接请求服务，保留超时、响应上限和失败轨迹。容器 Task 仍沿用受限文档代理，现有模型隔离网络未扩大。其端点授权和配置注入尚需迁移。其他后端部分容器装配仍在原位置，通用模型出口仍有后端包装及另一份独立实现。此次变更未完成这些部分。

定向验证覆盖 Codex 公共源码派发与任务准备、JiuwenSwarm 源码候选、LiteAgent 真实进程启动和取消、宿主工具直连及出口审计。单独复测 Worker 的取消证据和实际写回。此前四个官方源码原生验收对应变更 #2 之前的冻结补丁。此后未重建镜像和重跑矩阵，启用新容器入口须使用装有当前代码的镜像。按变更 #1 未运行全量。固定主审需对本次补丁追加复核。

### 追加变更 #2 的任务入口返修

Claude、DSH、Pi、JiuwenSwarm 的容器运行入口及源码入口已移入各自的 runner.py。公共 Task 层展开请求并提供候选目录和工作目录。Claude、DSH 和 Pi 继续使用任务私有工作区，编辑 Worker 使用原导出目录。JiuwenSwarm 保留镜像身份、环境和 profile 校验。已有镜像需随代码更新，JiuwenSwarm 的运行身份相应变化。

定向验证 15 项通过，覆盖任务入口、Broker、注册与候选准备。以现有 Claude 镜像覆盖当前框架代码，实际容器 Target 的快照插件节点 1 项通过。共享网关独立运行的上游路径节点 1 项通过。报告分别为 harness-amendment-2-runner-repair.xml、harness-claude-runner-repair.xml 和 harness-amendment-2-standalone-gateway.xml。旧原生证据继续对应各自冻结版本，其他镜像及全量矩阵未重跑。

当前容器内工具仍使用专属文档代理。现有内部网络提供模型出口，尚无可直接到达授权文档端点的受限连接。模型出口的剩余重复实现和容器工具直连仍待返修。此次未扩大容器网络访问或改变凭据归属。

### 追加变更 #2 的出口返修

Broker 仅从自身配置为批准的文档服务建立固定目标的 TCP 转发。候选保持原内部网络，无法选取新的 TCP 目的地。工具执行自己的 HTTP 请求并保留原 Host、TLS SNI 与证书校验。移除 LiteAgent 专属文档 HTTP 路由。文档服务配置注入任务环境，模型真实密钥留在模型出口。授权粒度是主机和端口，服务本身的接口权限由服务端执行。

Chat Completions 的容器与独立部署使用相同实现。Messages 和 Responses 复用公共记账基础与各自的协议实现。原独立 Chat Completions 的缺失用量仍产生告警，受管严格模式仍停止派发。

当前修订的本地模型与文档服务替身验收共 2 项通过，覆盖真实 LiteAgent 容器命中授权文档端点、无额外模型调用、拒绝直接访问宿主端口与未授权转发端口，以及 Broker 的凭据注入边界。另有 8 个网关定向用例通过，覆盖独立上游路径、缺失用量、Messages 用量和 SIGTERM 结算。报告见 harness-liteagent-service-container.xml 与 harness-model-egress-repair.xml。容器直连节点使用 HTTP 替身，未单独运行容器 HTTPS 服务节点。未复跑此前通过的入口迁移或全量矩阵。

### F1、C1、G1 边界返修

直接 Recipe 与 Experiment 的资源 Filter 按所选 Harness 查询可见资源规则。LiteAgent 允许隐藏固定工具在 Scope 内缺席，启动仍检查完整快照。固定 Codex 和源码 Codex 使用各自的资源声明。狼人杀 game 持有 LiteAgent 玩家会话和落盘，并将会话模块纳入评分指纹。宿主和容器入口使用框架协议网关，LiteAgent runtime 使用分配的地址和 token。Broker 继续识别可优雅结算的历史入口。

定向验证覆盖直接 Recipe、Scope、JiuwenSwarm 资源拒绝、LiteAgent 与 Codex 玩家接续、取消和回执落盘、三协议用量、Chat Completions SIGTERM、历史 Responses 结算、容器任务包凭据隔离和宿主工具直连。真实 Agent 使用本地模型替身。Broker 容器入口由替身引擎检查。真实 Docker、真实供应商、打包、全量及后端矩阵未复跑。

### 源码上限扩大到上游项目

四种源码 Target 将上游常规文件纳入 `project/**`，统一从快照的完整文件集恢复源码的增加、修改、删除和可执行位。独立目录避免上游与外围的同名文件混用。Node 构建从固定提交和专用缓存装配，避免沿用准备目录的旧编译输出。Codex 的候选锁文件可直接进入 Builder。JiuwenSwarm 保持纯源码归档发布及固定 Python 依赖。既有入口快照保留原产物键；Node、Python 及 Codex 发布使用原回执路径。

通过注册入口核查了现存的四个官方准备目录。Codex、DSH、Pi、JiuwenSwarm 的项目种子分别有 10472、20996、4776、7080 个文件。定向 pytest 11 项通过，pytest 报告 2.10 秒，墙钟 2.232 秒。四个新增参数节点覆盖注册清单、种子、收窄 Scope、快照修改、构建输入或源码归档和派发。Node 与 Rust 的编译和 Broker 派发使用替身，JiuwenSwarm 的归档真实发布。旧快照派发、旧身份正规化、产物丢失和回执复用使用定向旧节点验证。此次候选未执行 Docker 编译、原生模型调用、integration、全量或打包套件。前述原生测试对应此前冻结候选。

### 项目源码 Worker 派发边界

官方准备目录的项目文件数和原始字节分别为 Codex 10472 / 107329959、JiuwenSwarm 7080 / 162866260、DSH 20996 / 149508995、Pi 4776 / 56438858。共享 Broker 编辑路径在派发前检查 Scope 的可见文件数、原始字节和 Task JSON，超限提示同时收窄可编辑和只读文件。保留现有传输和回执限制。

定向 pytest 8 项通过，pytest 1.25 秒，墙钟 1.429 秒。新增测试通过 AgentClient 和实际 Task 工作区准备检查项目文件移交，以 Broker 与编辑替身写入真实临时文件，核对成功写回与三类超限均无派发。四个源码 Target 构建及发布节点一同复测。此次未执行真实 Docker Worker 或模型。


### 四批返修的变化与证据

- 源码 Target 采用后端命名的源码根。旧完整快照仍按上游相对路径构建并复用相同产物，新导入映射目标路径并沿用来源归档和摘要。
- Chat Completions 网关直接接收 `warn_unknown_usage`。Broker 的告警与计量策略由现有配置传递。
- LiteAgent Target 与 Worker 通过独立入口消费任务包，共用事件和终态回执格式。旧镜像继续走镜像内的旧入口。宿主在 Worker 暂存区接收编辑结果并复核 Scope。
- 七份旧 Experiment fixture 已退役。公开的 `load_legacy_experiment` 仍供显式迁移，其他 fixture 构造器继续服务各自的测试输入。

| 原断言或输入 | 承接 |
| --- | --- |
| SearchQA smoke 的非法输入、语义等价文件的来源摘要变化、缺失 Gate | 使用同名 v3 fixture。每个非法输入只改变目标字段，检查具体错误。循环继承属于旧格式。 |
| SearchQA smoke 的自备 QA、私有评分、重复成员及替换输入 | 直接在 v3 fixture 上替换数据字段，保留原 CLI 和隐私断言。 |
| SearchQA pilot 的独立 Worker、组件越界和模块收窄 | 同名 v3 fixture 进入装配，保留原 Scope 断言。 |
| HotpotQA 演进、MuSiQue 冻结迁移 | 同名 v3 fixture 使用原有本地 split 数据。保留私有输入、选中版本指纹、计量与恢复断言。 |
| AIME 中立提示词、输入隔离、评分器和预算 | 同名 v3 fixture 仅收窄样本数，保留 AIME 装配断言。 |
| 七份旧 fixture 的默认值与多层合并 | 旧继承图、旧合并规则和默认值断言随 fixture 退役。NQ、TriviaQA 两份旧文件无独立消费者。 |

### 官方 Harness 的角色装配与原生容器 Worker

原记录 `F_20261125_1513_official_harness_role_isolation`，作者 zhangzhongteng。

#### 复查返修

MiniAgent 容器 Worker 保留 `model_api: auto`，Broker 用运行器的模型名规则选择网关。宿主与容器的本地模型替身对照实际触发 Chat Completions 和 Responses。固定 SearchQA 派生 GEPA 配方使用 `auto` 走 Responses Worker，Target 继续使用 Chat Completions，验收包含候选评测、冻结迁移和恢复。

真实 Docker 恢复测试覆盖在途取消、已取回 Broker 回执但外层尚无结果、外层结果已持久化三个窗口。前两个窗口确认原资源已清理，恢复没有交付，随后以新执行身份重派。第三个窗口复用结果且无新增模型请求。回执另外核对完成时间，超时回执的拒绝由模拟测试覆盖。跨轮原生会话仍待接入。

本机未找到已完成的 JiuwenSwarm 镜像。离线重试复用了 AMD64 框架层，随后因缓存缺少锁定的 `imageio-ffmpeg==0.8.1` AMD64 wheel 停止，未执行 JiuwenSwarm 正式运行矩阵。

最终仓外 wheel 与手工准备的配对镜像通过 6 项真实 Docker 测试，包含固定 SearchQA 的 GEPA CLI 运行及已提交恢复。另从仓外安装验证了 `0.0.1`、Linux ARM64 及 OCI 版本标签匹配时，发行镜像查找可以离线选中本机镜像。

### Harness 资源声明与统一 AgentTarget

原记录 `F_20261119_0936_harness-agent-target`，作者 zhangzhongteng。

#### 验证

- 离线检查覆盖 Experiment 的类别和精确文件路径、独立 Worker、候选差异权限、提示词和 Skill 调用边界、失败用量与归档。
- wheel 验证从解包后的安装目录找到两个后端的 runner、声明和种子。
- Linux x86_64 / Python 3.12 容器中，锁定版 JiuwenSwarm 配合本地 HTTP 测试端点通过 9 个原生进程用例，覆盖 A/B Prompt、候选 Skill 的受控读回、显式零 Skill、Worker、Experiment 到 Recipe 评估及恢复，以及取消、超时和进程清理。
- 基线代码写出的 MiniAgent 旧运行可恢复原快照和已完成评估。JiuwenSwarm 旧零 Skill 运行在受控 CLI 边界验证同样的恢复行为，评估记录未重写。
- 扩大回归得到 453 通过、15 跳过和 1 失败。ACE 的 `ACE original task input changed` 在主检出基线与候选均复现，属于现有评分问题。全量回归提前停止。

### 角色隔离、连续会话与迁移的历史验收

原记录作者 zhangzhongteng，历史候选及报告沿用原标注。

#### 连续会话与发行镜像复验

上一轮为容器连续会话增加了独立算子。本轮已合入统一入口。宿主保管会话身份、当前检查点和在途执行归属。每轮以新执行身份启动容器，在同一容器路径加载已验证的原生会话状态，再以本轮选中的父快照填充工作区。回执核对会话、父快照、序号与完成时限，通过 Scope 校验后才提交候选。中断后先确认旧执行清理，再从已验证的检查点续接。现有宿主会话与默认独立调用配方维持各自的语义。

macOS ARM64 上两个真实 Docker 测试通过。使用离线会话替身的正式 Recipe 在三次尝试中成功编辑两次，中间一次在途超时；两次成功使用同一会话，第二次从本轮父候选继续，最终归档可恢复，三个容器资源全部清理。另以 AMD64 容器运行锁定版 JiuwenSwarm 原生驱动和本地 SSE 模型替身，两次交回有效修改，第二次请求包含第一轮历史，两个容器资源均清理。

同一次仓外运行让安装版 CLI 自动选择本机带 OCI 版本标签的 `0.0.1-linux-arm64` 镜像，完成 GEPA 的真实 Docker 编辑和原 SearchQA 评分，恢复时零新增模型请求。Broker 的实际 Worker 记录确认使用该镜像；此测试独立于先前显式镜像配对运行。

锁定依赖的 JiuwenSwarm AMD64 镜像随后在缓存基础上降低并发下载并延长下载超时后构建成功。容器 Worker 入口将网关专属推理选项留在网关，JiuwenSwarm 原生 Worker 接收其原接口支持的模型参数。

JiuwenSwarm 源码入口实测六项通过。固定 SearchQA 格式的一题基线使用原判分器并答对。GEPA、ACE、OPRO 和 Component 使用 JiuwenSwarm Target 与 Worker，AHE 使用 JiuwenSwarm Target 与 MiniAgent Worker。五个方法使用固定合成题及其确定性评分断言，均修改 `prompts/system.md`，选中候选的 Test 为 1/1，恢复无新增模型请求。AHE 与 Component 首次运行已完成编辑和评测，但测试误用仅能编辑单个 Prompt 的 Scope 预期。修正为各方法自己的 Scope 后，两项复验通过。源码测试入口见 [JiuwenSwarm 方法矩阵](../../../tests/integration/experiments/test_jiuwenswarm_methods.py)。

最终 wheel 重新构建并核对连续会话算子、模板和容器入口均已打包。同一 wheel 在仓外环境安装并装入带版本标签的本机镜像。自动选镜像的 SearchQA GEPA 用例复验通过，运行记录核对了实际镜像、候选、原判分、冻结迁移和恢复。角色装配、回执交付、旧会话和恢复相关的行为回归为 143 项通过。

另外从 `2271e317` 的源码启动实际旧 Broker。当前公开 Experiment 执行入口使用 CLI 同样的 Broker 装配路径。一题基线完成 Docker 评测，显式容器 Worker 配方在派发前返回升级提示，Broker 执行记录数与本地模型请求数均未增加。

本轮连续会话需要显式选择会话模板并提供对应 Broker。正式 Recipe 的中断场景使用离线会话替身，两轮锁定 JiuwenSwarm 使用本地 SSE 模型替身。其他宿主平台、发行仓库拉取、付费模型和旧归档全组合仍待验证。设计和实施记录提交固定主审复核后再更新交付状态。

#### 会话检查点与外层结果恢复

检查点和会话状态先于受管 Optimize 结果写入。异常退出会留下已推进的会话，重复 attempt 检查随即拒绝该逻辑调用。容器会话现在通过执行器的结果准入判断上一轮是否可复用。已提交结果对应的检查点保留。确认旧执行和 Broker 资源已结束后，尚无可复用结果的轮次撤销检查点、回执和派发标记，并按原阶段重试规则从原父候选重派。宿主会话 Manager 及其冻结身份沿用原实现。

故障注入在会话第 2 轮进入 ready 后退出 Worker，此时执行器无 `result.json`。修复前恢复跳过该轮。修复后，在真实 Docker 和离线会话替身下，同一逻辑调用只重派一次，沿用原父候选，会话历史只包含一份该轮编辑。复开已完成归档未新增版本或 Broker 记录。旧执行与三次成功编辑的容器资源均确认清理。真实 Docker 的在途超时回归及锁定 JiuwenSwarm 两轮 SSE 替身测试均通过。宿主会话与 kernel 恢复行为回归为 118 项通过。[定向测试](../../../tests/integration/recovery/test_container_continuous_session.py)

#### Worker 与连续会话入口收敛

五份正式 AHE Experiment 和 JiuwenSwarm 方法模板将 MiniAgent 与编辑预算写入 Worker。内核按归一化的操作及后端准入 AHE 编辑。容器派发和 Broker 预算检查读取相同的有效预算，诊断和 Target 每题预算独立生效。Experiment 摘要涵盖所选 Worker 后端、镜像、操作和编辑预算。

容器连续会话的宿主请求、检查点取回、资源清理和回退由连续会话适配器维护。写入在途记录前退出时，适配器从上轮会话状态继续。检查点先落盘而外层结果缺失时，适配器确认旧 Broker 资源清理后回退。外层结果已经落盘时，执行器恢复结果并保留对应检查点。本机会话保留原重试行为。

##### 本轮复验

候选基于 `2271e317` 加工作树差异。macOS ARM64 上，用离线依赖缓存构建 wheel，SHA-256 为 `98988c98d67b808c7a09504ce5de9a784d6b63744b8d035abeecb2f4fcffa6d5`。宿主在仓外安装该 wheel。Docker 镜像使用同一 wheel。

- 仓外安装版通过 1 项 AHE 测试。固定合成题和本地模型替身贯通准备、诊断、编辑、Gate、最终评分和恢复。选中候选的 Test 为 1/1，恢复未增加模型请求，Broker 确认隔离资源已清理。该用例采用确定性的替身评分器。
- 真实 Docker 的离线连续会话替身通过 4 项回归。用例覆盖在途超时、记录在途执行前退出、会话检查点写入后且外层结果写入前退出，以及外层结果已写入且阶段日志尚未提交。用例核对同一原生会话历史、本轮父候选内容、重派次数和旧资源清理。通用编辑桥、本机模型替身与 Scope 的 4 项回归另行通过。
- 定向源码组 391 项通过，8 项因未启用可选 QA 依赖跳过，1 项受普通沙箱的回环监听限制。该项已纳入上面的本机模型替身重跑并通过。源码组包含角色装配、预算、回执、CANNBench 与本机会话。固定独立主审复核了论文和 CANNBench 路径及模型替身场景。

固定独立主审通过。会话逻辑归属、Doctor 结构化错误和冻结缺省预算三项问题经返修后均已复核闭合。主审核对了最终 wheel、Docker 日志以及定向回归。

本轮验证使用已有镜像缓存和替身。真实提供商、发行仓库拉取、其他宿主平台及历史归档全组合待验证。已有归档若固定了本次改动的组件实现摘要，应使用创建归档的版本继续执行。

#### AHE 编辑配置与连续会话模型

新运行通过 Optimize 选择编辑器。MiniAgent 使用 Worker 的操作能力、模型和预算。命令型 AHE 使用 Optimize 的命令配置和时限。显式 WorkSwarm 方法 Recipe 仍执行 WorkSwarm。Lab 从 JiuwenSwarm 模板生成内置 AHE 时写入 MiniAgent Worker，保留 JiuwenSwarm Target。旧冻结清单保留 Optimize、已冻结的 Worker 与路由选项。恢复准备时，原来仅在策略中记录的编辑预算补入缺失的 Worker 预算。

连续会话的容器路由取自 `session.model`。显式同值与省略路由得到相同的规范化配置，冲突在派发前拒绝。已运行归档继续核对既有实现指纹，指纹不同的旧归档用其原版本恢复。

独立审查发现的旧冻结预算和 Lab 生成问题均已返修并复验。命令编辑进程通过已冻结参数交付候选，恢复无重复编辑。当前源码镜像在 OrbStack 上通过一轮 MiniAgent 容器 AHE，使用本地模型替身完成编辑、评分和恢复。普通 AgenticMutator 和原生 Worker 交付等定向回归另有 70 项通过。

最终定向回归通过 180 项。真实 Docker 连续会话覆盖四个恢复窗口，并使用锁定的 JiuwenSwarm 容器和 SSE 模型替身完成两轮编辑。上游请求均使用由 `session.model` 选中的注册模型，第二轮继承原生会话 ID 和历史。真实模型与发行版 wheel 未在本轮重跑。

命令型 AHE 的预检按执行位置处理。同一条宿主缺失的 `/opt/corsi-env/bin/python` 在 `process` 配置中于首次模型请求前报错，在 `container` 配置中由 Broker 派发到本地镜像。真实 Docker 用例完成候选编辑和评分，确认清理成功，恢复时复用原编辑回执。


#### 与官方 Harness 合并后的执行链

在 `efb1c980` 上重放宿主 CLI、用户指南、容器角色和 AHE 配置四个主题。保留官方 Harness 注册入口、Jiuwen 可信原生模板、源码 Target 产物挂载和评测 `attempt_id`。宿主统一由 `AgentClient` 接收调用，容器 Worker 通过共享 `ContainerWorker`、注册容器入口及 Broker `workspace` 文件通道交付编辑。旧客户端导入保留为兼容别名。自动 Broker 的 MiniAgent Worker 路径增加可协商的工作区传输能力，已有官方后端沿用各自的 Broker 能力声明。绑定、超时及恢复契约见 [S_15](../specs/corsi/S_15_agent-components.md#3-worker-计量与进程生命周期)。

#### 统一迁移 Worker 配方

后续返修移除上文记录的 Worker 导入别名。配方规范化统一转换旧客户端引用，同一 `AgentClient` 按有效 Worker 选项选择 `ContainerWorker` 或本机进程。AHE 转换和正式装配共用编辑预算，旧冻结 Experiment 中仅在策略保存的自定义预算继续用于准备。JiuwenSwarm 的默认容器选择适用于两种输入。显式进程和 Worker 本地环境继续可用。

连续会话仍按独立协议恢复。已有归档继续以原冻结实现、输入摘要和评分记录为准。旧代码身份已经冻结的运行需使用对应版本恢复。

以 `697cb8ba` 为基线的返修候选在 macOS ARM64 和 OrbStack 上使用本地模型替身验收。由两份既有镜像安装候选 wheel 后，旧与现行 JiuwenSwarm 引用各完成一次容器 ask，计量完整且资源清理。MiniAgent AHE 的一次 edit 产生一条 Broker 执行记录、两次模型请求，保留只读文件且完成资源清理。Linux AMD64 镜像中的显式 JiuwenSwarm process 调用返回 42，计量一次模型请求。仓外 wheel 的 CLI 准备、运行、恢复和报告用例通过。Worker、配方、CLI 身份校验与恢复定向组 704 项通过、9 项跳过，收尾复验 34 项通过，覆盖 Lab 生成和范围保存。候选与基线均复现三项测试夹具或预期漂移，以及 JiuwenSwarm 双文件编辑替身仅改动一个文件的问题。未使用真实模型供应商进行验收。

JiuwenSwarm 和 MiniAgent 的 Worker 适配器各由一个同名模块维护。JiuwenSwarm 的进程和容器入口共用该模块，发布身份按合并后的文件计算摘要。MiniAgent 的 ask/edit 提示词随适配器维护。本次目录调整通过 46 项定向测试和 4 个子测试，另有 2 项 Windows junction 用例按平台跳过。

### 框架任务入口与后端启动交接

本轮基于 `e79e6b48` 的既有工作树实施。D1 更新目标文件树和角色交接。C1 改名保留脚本字节。C2 由 Codex 先验证固定/源码交接，再迁移其他后端。适配器负责启动包装、请求和角色，runner 负责装配已选候选和启动上游。保留历史镜像入口，避免旧冻结运行依赖新发行镜像。共享任务布局及回执由 `task_entry.py` 维护。

Broker 启动时先找镜像里的当前网关模块，历史镜像沿用原 Responses 或 Messages 模块，Chat 可使用同一份框架网关源码。新旧 Chat/Responses 启动形态均可由 Broker 识别并结算。LiteAgent 继续使用公开能力名、单份资源清单、运行时注入的直连工具配置和调用方会话。

#### 共享验证命令

宿主为 macOS ARM64 / CPython 3.13.18。下列节点从工作树根以 `PYTHONPATH=src:. ../../.venv/bin/python -m pytest -q` 执行，复查批次禁用默认 addopts。Docker 节点使用同一 pytest 命令加 `-o addopts='' --tb=short --durations=0` 和各后端镜像变量，模型替身在 `host.docker.internal`。容器为 Python 3.12，JiuwenSwarm 用 Linux amd64，其他候选镜像用 Linux arm64。仓外 CLI 用 `/tmp/corsi-entry-verified-venv/bin/python` 与本轮安装 wheel。最后构建的 wheel SHA-256 为 `61fe7c580f65eaac9f0eb8c069fd4545ae983b887178276d0f54d0f297c04a01`。

| 批次 | 定向组 | pytest 结果 |
| --- | --- | --- |
| C1 | Codex 部分输出超时、JiuwenSwarm 来源校验、连续会话 Driver 两轮、源码配置冻结 | 4 通过，0.14 秒 |
| C2 Codex | 固定及源码 Task 交接、源码产物派发、`tests/adapters/targets/harness/test_task_entry.py::test_task_entry_consumes_request_and_emits_result` | 4 通过，0.15 秒 |
| C2 其他后端 | JiuwenSwarm 源码规范化、两个版本的回执复用、Worker 模板，以及 `tests/adapters/targets/harness/test_task_entry.py::test_liteagent_target_events_and_answer_reach_broker_caller` | 5 通过，0.37 秒 |
| 审查返修 | `tests/adapters/broker/test_experiment_broker.py::test_create_preserves_security_and_effective_task_budgets`、同文件 `test_restarted_broker_stops_legacy_responses_gateway_before_collecting_audit`，JiuwenSwarm 派发、规范化及基线源码回执 | 5 通过，0.14 秒 |

LiteAgent 共享协议实测在真实 Python 进程中消费 Broker 生成的命令，核对事件、终态和请求清理，后端调用使用替身。容器尝试首次在继承的 `PYTHONPATH` 下误加载原镜像旧源码，表现为网关 HTTP 408。清空临时验证镜像的 `PYTHONPATH` 后复跑，真实 SDK/CLI 成功到达本地模型替身。另以旧 Codex 镜像验证启动回退。专属断言和用例见各后端 F。

独立主审只读复用测试证据。检查发现基线 JiuwenSwarm 发布身份和旧网关启动两个缺口，返修保留精确摘要并兼容历史网关及 Task 入口。审查复核了两处返修及六后端调用链。测试范围限于明确 node ID，本轮未执行真实供应商、全量或整目录测试。

#### DSH、Pi、Claude 容器角色交接返修

三个注册的适配器入口消费框架请求，为 Target 传递候选目录，为 Worker 传递工作目录，按 ask/edit 选择工具可用性。DSH 和 Pi 的源码入口另传已选产物。runner 保留上游参数映射、资源装配、版本及产物校验、终态和使用量回执。框架请求、角色字段和操作名在适配器内消费。首轮实现仅拆开文件位置，runner 仍接收完整请求及操作名。本次返修保留既有注册名和旧镜像入口选择。

宿主 macOS ARM64 / Python 3.13.18。在工作树根使用 `PYTHONPATH=src:. ../../.venv/bin/python -m pytest -o addopts='' -q`，逐一传入 `tests/adapters/targets/harness/test_native_role_handoff.py::test_registered_task_hands_backend_inputs_to_runner[dsh]`、同节点 `[pi]` 及 `[claude]`，3 项通过，0.44 秒。断言注册入口的 Target、ask、edit、非法操作及两个源码入口的参数与回执。共用任务协议、Codex、JiuwenSwarm、LiteAgent 沿用前节证据。真实 Docker 定向证据见各后端 F。

三镜像安装 wheel SHA-256 `c1ca7f5f45a1e09504f1a33ee1e496bca509df8c2b5beb1f5d28bdb55fb3c877`。六节点首轮 5 通过、1 失败（26.36 秒），Pi 的旧启动路径断言修正后，前后镜像同节点各通过一次。最终六节点均有通过证据。独立主审只读核对角色交接、回执和冻结入口，复用开发测试证据。DSH 源码注册与 Broker 仅开放 Target，直接构造容器 Worker 请求的行为沿用原实现。

### 提交前验证

Ruff 0.17.3 按本仓规则及 pycodestyle `E/W` 检查 248 个待提交 Python 文件，行宽采用仓库配置的 100。相同文件均通过 CPython 3.11.18 的源码编译。两项涉及文本契约的调整保持原行为。LiteAgent Worker 用例直接核对 Worker 入口和 edit 工作区回传，RSI Lab 的注册元组按字段换行并保留单个模块名字面量，目录测试通过 `refresh` 读取当前仓库清单。

Codex 和 JiuwenSwarm 的自有 `runtime/run_agent.py` 随排版更新源码字节。JiuwenSwarm 当前发布声明记录新入口摘要 `3f45021184b4dab4fa80cfa120d95871790120e824a1c92d7fcb725909fd98f2`。三个旧发布声明继续识别 `runtime/entry.py` 摘要 `bafb3b56273b7e2f04e7bb61152df7c74a78db98d4d12073d665a68ba7f42bc2`。真实 Docker 分别使用当前候选和 `e79e6b48` 镜像完成固定 Target，检查使用量、终态和资源回收。Codex 固定版也在当前和同发行版历史镜像完成，另用移除 Task 入口的验证镜像检查缺入口时拒绝派发。

真实 Docker 12 项通过。使用本地模型替身，覆盖 Codex 固定 Target 与身份拒绝、DSH/Pi/Claude ask/edit、JiuwenSwarm 新旧 Target、LiteAgent 工具服务及 Worker 写回，以及 Codex 的入口回退和缺入口。六个验证镜像装入 wheel `14afeb69aa10e5014db4a93c98fcb71781f79d6f574db0befa99a8c2c2d1df8f`。仓外安装最终 wheel `ef844de50d99b40b95536a60a1b24acfbe96767073c0d0e9838121ff40ca3358` 后，2 项通过。最终 wheel 的 LiteAgent 工具服务及 Worker 写回 2 项真实 Docker 复测通过。最终 wheel 相比六镜像初始验证版只改注册表排版、LiteAgent Worker 文件末尾空行及 `RECORD`。内核注册 30 项、RSI Lab 后端 108 项及前端 25 项通过。验证使用 macOS ARM64、OrbStack 与本地模型替身，未运行未选定的全集成用例或真实模型供应商。
