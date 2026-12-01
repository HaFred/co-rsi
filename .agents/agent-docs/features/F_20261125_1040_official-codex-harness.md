---
id: F_20261125_1040_official-codex-harness
title: 官方 Codex Worker 与固定内核 Target 实施记录
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules:
- src/corsi/agents/codex
- src/corsi/adapters/workers
- src/corsi/run
files:
- src/corsi/adapters/targets/harness/codex.py
- src/corsi/agents/codex/runner.py
- src/corsi/agents/codex/runtime/run_agent.py
- src/corsi/adapters/workers/codex.py
- containers/agents/Dockerfile
designs:
- D-20261125-1040-official-harness-integration
---

# 官方 Codex Worker 与固定内核 Target 实施记录

## 交付范围

固定 Target 与 Worker 使用官方 SDK 和锁定运行时。`codex-source` 构建同一快照的候选源码，独立绑定 Prompt 与插件。本轮已有 ARM64 Rust 原生构建与 SDK 请求双标记证据，使用本地模型替身，覆盖并发、复用与缺失拒绝。历史报告为 `harness-codex-official-source.xml`。

公共派发和后续验证范围见[公共实施](F_20261130_1232_harness-runtime-liteagent.md)。

早期 Python Harness 的合并兼容属于历史分支语义。保留 Windows 固定资源字节、依赖解释及冻结保全证据。当前 Responses 按共享出口协议运行，协议故障与修复见 [Responses 故障记录](../bugfix/corsi/B_20261119_1607_codex-responses-review.md)。

## 实现与依据

以下记录对应各自注明的实施版本。

当前契约见 [Agent 正式接入组件规约](../specs/corsi/S_15_agent-components.md#官方-codex-固定内核-target-与通用-worker)。

官方稳定版选择 `rust-v0.172.0`，完整 commit 为 `3d86e43b075adeba2193ec5c22ac92f55afd82e6`。使用同版本的 Python SDK 和预编译运行时，沿用 Broker 的隔离、Responses 网关、取消与审计。固定内核与候选外围资源独立标识。通用 Worker 通过 Scope 暂存并验证写回。Python Core 的现行种子和文件哈希清单已退役，历史设计与档案仍可供原运行追溯。

## 验证结果

本次验证基于 `f58ffd28` 与当前工作区差异。Linux amd64 Task 镜像在 OrbStack 上构建，镜像 ID 为 `sha256:9f855acfa71a2bbe7c35b9b2826229f10911b85bd7e4d229fa1913f65314a5af`。容器中 `codex --version` 返回 `codex-cli 0.172.0`，`rustc` 和 `cargo` 均不可用。

| 验证 | 实际结果 |
| --- | --- |
| 公开配置、兼容失败、Scope、Filter、RSI Lab、Harness 选择 | 86 项通过，包含本机官方 app-server 与模型替身。 |
| Responses 故障和 `agentic_mutator` CLI 相关回归 | 65 项通过，包含本机官方 app-server 和可信网关。 |
| Linux amd64 真 Docker Broker 与本地模型替身 | 6 项通过，覆盖候选指令、插件 Skill、shell 结果回传、三种取消后的审计和清理、通用 Worker 问答及编辑。仓外 wheel 调用 `corsi evaluate`，SearchQA fixture 评分为 1/1，`--resume` 沿用结果，模型替身总计收到一次请求。 |
| 现有仓外 wheel 流程 | 2 项通过，覆盖内置配方装配及 MiniAgent 准备、迁移、运行和恢复。 |

Docker 用例使用独立运行标识。此前复跑中复用固定标识时，Docker 返回容器名称冲突，导致 Broker 创建阶段报错。验收入口见 `tests/integration/sandbox/test_codex_sdk_broker.py`。真实模型服务凭据未配置，真实模型验收尚未执行。内核源码演进 Target 属于后续阶段。


## 发行身份跨容器校验返修

复查发现，控制端原先仅在归一化配方时校验发行身份，容器仅核对镜像内的包版本。两个检查之间缺少身份交接，其他发行版镜像可以执行模型调用并返回候选文件。现在 Worker 和 Target 均将冻结身份传给 Broker Task，容器核对镜像身份后才启动 Codex。控制端使用具备该校验的注册入口，使旧镜像在模型派发前停止。

返修版基于 `f58ffd28` 与本工作区差异。Linux amd64 镜像 ID 为 `sha256:29d8f4a98148f79a08a0a5577038700b36df61943c6870bb45ec1c5d0a3fc899`。

- 定向行为回归 66 项通过。
- 真实 Docker Broker 和本地模型替身 9 项通过。版本差异、同版本 commit 差异、旧镜像缺少校验入口三个场景均覆盖 Worker 问答、Worker 编辑和固定 Target。三个场景的模型请求与 Worker 写回均为零。
- 重新构建并仓外安装 wheel，现有打包回归 2 项通过。Docker 用例包含仓外 SearchQA `evaluate --resume`，确认已归档的发行身份匹配冻结配置，恢复期间无重复模型请求。
- 当前环境未配置独立 Responses 模型凭据，真实模型验收未执行。

### Codex 内核源码 Target 实施与验收

原记录 `F_20261125_1223_codex-native-source-target`，作者 zhangzhongteng。

基于 `f58ffd28` 及当前 worktree 差异。锁定 [官方发布版本](https://github.com/openai/codex/releases/tag/rust-v0.172.0) `rust-v0.172.0` 与 commit `3d86e43b075adeba2193ec5c22ac92f55afd82e6`。当前接口见 [Agent 组件规约](../specs/corsi/S_15_agent-components.md#codex-内核源码-target)。

#### 构建与执行

显式准备在仓外保留上游 checkout 和缓存。官方 tag 将 workspace 版本设为 `0.172.0`，原 `Cargo.lock` 的本地 workspace 包版本仍为 `0.0.0`。准备过程生成仓外锁文件，只同步本地 workspace 包版本，保持第三方版本、摘要与来源，后续一律使用 `--locked`。锁文件摘要为 `0c017d96dae581ea09834ddbda7c572dd48e771cf86e9f87f8b3bcb4ab16f686`。

单文件候选读取独立副本，编译在无网络容器中进行。Broker 只读挂载候选二进制，官方 SDK 使用绝对路径启动。基线与候选保留各自产物回执。复查同一候选时复用已发布的二进制。

#### 测量

在 Docker Linux ARM64 原生平台运行，VM 提供 10 CPU 和约 11.7 GiB 内存，构建容器限 4 CPU、8 GiB、Cargo 4 jobs。构建配置为 `dev-small`。构建镜像 `sha256:3703cd814be2b33ab3cd527445a8b044599f1898c8b301337a9413d0f6256d49`，验收 Task 镜像 `sha256:ee90baa480bea9618e2f38e42d7e742af1f8183d44c995e1bc1c5ff96f0d8261`。

| 场景 | Cargo 容器耗时 | 准备与发布合计 | 容器期间磁盘峰值增量 | 留存二进制 |
| --- | ---: | ---: | ---: | ---: |
| 空编译缓存的基线 | 642.252 s | — | 15.26 GiB | 373.53 MiB |
| 单文件候选 1 | 191.718 s | 249.099 s | 3.81 GiB | 373.53 MiB |
| 单文件候选 2 | 194.695 s | 253.666 s | 3.81 GiB | 373.53 MiB |

仓外 Cargo 缓存为 3.82 GiB，基线编译缓存为 11.96 GiB。保留基线和两个候选合计 1120.58 MiB，两个候选相对于只保留基线新增 747.05 MiB。候选的临时构建目录已回收。两个候选从开始到发布前的宿主可用空间降幅均为 22.89 GiB，包含工作区复制，这是发布前单点读数。表中的容器期间峰值取自每秒采样。两类读数均包含同一卷上的其他 I/O。增量的准备与发布时间包含复制基线缓存和产物校验。

基线编译从空编译缓存开始。成功这轮复用已准备的 Git 依赖缓存并继续下载 registry crate。先前全历史拉取 ICU 遇到 TLS 断流，已按上游 Git 子模块记录的完整 commit 验证并以本地浅镜像恢复。全空网络依赖缓存的一次性耗时未测得。

#### 验收

- 定向回归 78 项通过。源 Target 的本地用例包含公共配方计划与准备、并发复用、产物损坏与缺失、取消与清理不确定。原生小型 Rust fixture 验证真实构建容器的取消和产物缓存。
- 真实 Docker Broker 回归 10 项通过，包含既有 Worker、固定 Target 及无 Rust 测试镜像中的受控产物启动。
- 官方源码的基线及两个标记候选通过公共 AgentTarget 评测，实际 Responses 请求仅在对应候选中包含其标记。两次并发及重新创建 Target 均复用同一候选产物。系统 PATH 的假 Codex 与调用者配置目录的 canary 未触及。缓存复跑暂移已登记二进制，公共 Target 明确报错，模型替身接收的请求数未增加。
- 仓外 wheel 的 SearchQA `evaluate --resume` 使用真实编译的基线，通过本地模型替身得到 1/1。恢复未再次请求模型。该用例与 2 项打包回归均通过。
- 当前环境缺少独立 Responses 凭据。以上模型调用使用本地替身。此次实测架构为 ARM64。

#### 复查返修

候选复制期间检查磁盘余量。低于 30 GiB 时取消复制进程，确认清理后回收临时工作区。复制进程或基线构建容器的回收无法确认时，记录失败原因并阻断在原目录重新构建。三项故障注入回归覆盖低空间停止复制、复制清理不确定时保留现场，以及基线清理不确定时拒绝重试。

返修后的工作树通过 30 项回归。ARM64 Rust 容器重新完成小型 fixture 的冷构建、增量构建和取消。公共 AgentTarget 复用已编译的官方基线与两个候选，重新验证请求标记、并发复用、重建 Target 和产物缺失时零模型请求。新构建并在仓外安装的 wheel 分别通过固定内核与源码 Target 的 SearchQA 评测和恢复，两次恢复均未重复请求各自的本地模型替身。旧 Task 镜像拒绝用例本轮未重跑。官方源码构建耗时沿用上面的历史实测。

### Codex远端合入与本地中性命名及Windows固定资源兼容

原记录 `B_20261119_2046_codex-merge-compatibility`，作者 longyongliu。

用户授权拉取并解决冲突，不授权提交或推送。分支co-rsi-architecture从2ab8b2f快进至corsi远端81a419b，新增Codex Python Harness。合并前对117项本地修改/未跟踪文件做独立字节备份并记录冻结运行输入、镜像身份；自动暂存3a709fc保留为回退备份。

冲突涉及四份生成索引、S_15两段内容及旧model_gateway路径的modify/delete。S_15保留Codex新增规约与本地Jiuwen诊断/超时规约、两份design引用；索引由既有工具重建。远端Responses所需的request_path/terminal_events分支迁入本地已重命名benchmark_runtime/model_gateway.py，新Responses网关及测试改为导入该路径；旧路径继续删除，不恢复空壳。新测试Worker类名随本地中性命名改为EvolutionTextClient。Broker自动合并后同时保留Responses能力与本地执行恢复修复。

不修改Codex候选核心实现，不因合并重建/重启当前实验镜像或控制器，不修改根.env、旧运行输入、数据、预算或终态。

#### Windows字节问题

远端upstream.json逐文件固定seed摘要，而Windows检出将82份非Python资源转换为CRLF，导致摘要不符。逐文件核对Git HEAD对象摘要等于upstream.json，且工作区仅换行不同后，恢复原始Git对象字节。在.gitattributes仅对Codex seed/**添加-text，禁止这些受摘要约束的资产自动换行转换；所有seed内容仍与HEAD一致，无候选核心补丁。

#### 验证与环境

首次离线回归暴露旧Worker断言、固定资源摘要，以及Responses工具回传aborted。后者归档事件明确为No module named tree_sitter：旧Jiuwen验证镜像缺Codex可选依赖，而非合并丢失工具执行逻辑。在独立corsi-merge-validation:20261119-01镜像按uv.lock补齐tree-sitter0.25.2和tree-sitter-bash0.25.1；不修改原实验镜像。

最终源码只读、禁网、无Docker socket回归151 passed、19 subtests passed、6 skipped，123.79秒。含Codex实际候选子进程和本地模拟Responses工具往返/失败终态、公共Harness、Broker、MiniAgent SSE、Jiuwen runner、命名兼容、报告和本地执行恢复。6项yaml_resources测试因未提供配套Task镜像与socket跳过，不宣称通过。新依赖构建允许下载锁定包，所有测试零付费模型调用；未运行格式化或静态检查。

证据根local_runs/20261119-remote-codex-merge：manifest.json、working-tree.patch、preservation.json、pinned-bytes.json、merged-final-regression.xml及前轮失败收据。冻结镜像身份与smoke/joint输入哈希均未改变，未丢失本地文件，无unmerged或staged条目。网关新文件的计划内差异为迁入远端Responses分支。

合并期间旧冻结Jiuwen联合组自行结束，final_complete=true但usage_context有3条不完整用量，阶段验收停止；它仍运行旧timeout镜像，不把该结果归因于本次源码合入。后续实验验收和迁移另行处理，不为本次合并重跑付费调用。

### 2026-11-30 当前任务交接

固定与源码 Task 选择相同 SDK runner。源码适配器传递候选产物，runner 以 `python -I -B runtime/run_agent.py` 启动隔离 SDK 子进程。 共享协议的验证及环境见[公共实施](F_20261130_1232_harness-runtime-liteagent.md#框架任务入口与后端启动交接)。

宿主 Codex 节点 `tests/agents/codex/test_runner_failure.py::test_timeout_is_nonempty_and_preserves_partial_native_events` 随 C1 通过。
`tests/agents/codex/test_source_target.py::test_container_source_runner_uses_framework_prepared_task[fixed]` 和同节点 `[source]`、`test_source_target_dispatches_resolved_artifact_only` 随 C2 Codex 组通过。

真实 Docker 和本地模型替身使用 `CORSI_CODEX_TASK_IMAGE=corsi-entry-migration-codex:local`（`0de4a9cb066c`）。`tests/integration/sandbox/test_codex_sdk_broker.py::test_codex_responses_sdk_tools_and_audit_in_broker_image` 通过，2.62 秒。`test_source_artifact_mount_controls_official_sdk_binary` 通过，4.45 秒。源码节点用候选 launcher 验证实际挂载和 SDK 二进制选取。以只有旧模块的 `corsi-harness-candidate-codex:local` 重派固定版节点，网关及 Task 回退均成功，1 通过，3.11 秒。
