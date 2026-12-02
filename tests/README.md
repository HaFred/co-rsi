# 测试导航与运行

模块测试跟随源码职责，跨模块测试跟随最终验证的运行场景。目录用来找维护对象，文件名用来找具体行为。

确定本次改动应运行哪些用例，见[选测规则](AGENTS.md)。

## 按模块查找

| 维护对象 | 测试入口 |
| --- | --- |
| 公共接口和输出校验 | [contracts/](contracts) |
| Recipe、注册、候选与执行器 | [kernel/](kernel) |
| 编排运行时的调用、状态与证据 | [orchestration/](orchestration) |
| 快照、Scope、计量、归档、日志与沙箱 | [substrate/](substrate) |
| 历史配置、记录格式和旧运行恢复 | [compatibility/](compatibility) |
| 数据准备与评分 | [adapters/benchmarks/](adapters/benchmarks) |
| 候选执行 | [adapters/targets/](adapters/targets) |
| Worker 派发、回收与工作区写回 | [adapters/workers/](adapters/workers) |
| Broker、进程监督和共享选项 | [adapters/broker/](adapters/broker)、[adapters/process/](adapters/process) 和 [adapters/shared/](adapters/shared) |
| Harness 的种子、runner、profile 和资源 | [agents/](agents)，具体用例见 [Harness 专项验证](#harness-专项验证) |
| 算子与编排器策略 | [library/common/](library/common) 按阶段和通用编排查找，[library/algorithms/](library/algorithms) 按算法查找 |
| 运行准备、预检与归档读取 | [run/](run)、[doctor/](doctor) 和 [reports/](reports) |
| 官方配方、研究对照与 RSI Lab | [examples/](examples)、[experiments/](experiments) 和 [plugins/rsi_lab/](plugins/rsi_lab) |
| 测试支持 | [跨模块替身](support)、[测试材料](fixtures)、[公共 fixture](conftest.py)（配置校验、主机自检、直接评估） |

单文件专用辅助随测试定义。同一测试模块共享的 pytest fixture 归就近的 `conftest.py`，普通调用和独立进程共用的组件按职责放在对应测试目录。受管组件使用完整模块名。变更绑定前核对 YAML、子进程入口以及容器和仓外安装的文件复制路径。仓库资源通过 `tests.support.paths.PROJECT` 定位。

## 按场景查找

| 验证场景 | 测试入口 |
| --- | --- |
| 算法闭环、候选提交、准入和预算终止 | [integration/pipelines/](integration/pipelines) |
| Paper 配方单轮端到端执行 | [test_paper_recipe.py](integration/pipelines/test_paper_recipe.py) |
| 成对评估结果传入 Gate 并参与准入裁决 | [test_pairwise_hook.py](integration/pipelines/test_pairwise_hook.py) |
| 中断、续跑、结果复用和计量恢复 | [integration/recovery/](integration/recovery) |
| 运行中的受管执行、并发和日志传播 | [integration/runtime/](integration/runtime)。使用真实子进程的用例需 POSIX 环境、回环网络和进程查询权限。 |
| Recipe、注册组件及声明的资源 | [integration/assembly/](integration/assembly) |
| 命令入口与产物 | [integration/cli/](integration/cli) |
| 独立安装后的加载、执行与恢复 | [integration/packaging/](integration/packaging)。按[安装指南](../docs/zh/how-to/install.md#使用-pip-安装)在仓外安装 wheel，将 `CORSI_INSTALLED_PYTHON` 指向安装环境的 Python，再运行 [test_agent_package.py](integration/packaging/test_agent_package.py)。 |
| 试验配置到基线、演进或冻结评估 | [integration/experiments/](integration/experiments)。从 schema 3 配置起步，错误用例只改变目标字段并核对失败原因。 |
| Harness 从公开入口运行 | [integration/harness/](integration/harness) |
| 容器、代理和 Broker 的交互 | [integration/sandbox/](integration/sandbox) |
| 由插件配置发起运行和导出 | [integration/rsi_lab/](integration/rsi_lab)。前端用例用 `node --test tests/plugins/rsi_lab/rsi_lab_frontend.cjs` 运行。 |

### Harness 专项验证

从公开注册入口选择候选，通过后端请求、工具回执或任务产物检查资源是否实际生效。 复现后端结果时，记录候选版本、使用的镜像和模型来源。

| 改动 | 入口 | 可观测断言 |
| --- | --- | --- |
| 注册、资源清单、种子 | [run/test_harness_selection.py](run/test_harness_selection.py)、[agents/](agents) | 正式注册名能准备种子和冻结声明，固定版与源码版选择各自的类别，跨类别路径在准备时被拒绝，支持的 Target 和 Worker 矩阵与声明相符。 |
| 框架派发、任务包、结果、清理 | [adapters/targets/harness/](adapters/targets/harness)、[adapters/broker/](adapters/broker)、[adapters/process/](adapters/process) | 用一个替身覆盖共享路径。核对入口交给后端的题目、候选文件、截止时间及返回的答案和用量。取消后核对进程、容器和网络的回收结果。 |
| 后端启动与资源装配 | [agents/](agents)、[integration/sandbox/](integration/sandbox) | 用公开注册入口执行默认种子，再执行修改后快照。固定题目和模型替身，用不同标记确认实际加载的快照。分别观察 system prompt、Skill 正文或工具结果、插件注册和实际调用、配置开关的效果。 |
| 源码构建与发布 | [agents/test_node_source_publication.py](agents/test_node_source_publication.py)、[agents/codex/test_source_target.py](agents/codex/test_source_target.py)、[agents/jiuwenswarm/test_source_target.py](agents/jiuwenswarm/test_source_target.py) | 同一输入复用产物，源码变化改变产物身份，损坏或缺失回执失败。原生执行从同一候选读取源码和外围资源，用独立标记核对实际请求。共享 Node 发布机制在公共用例验证，各后端验证自己的编译产物、加载和运行。 |
| 工具服务与模型出口 | [LiteAgent 进程用例](agents/liteagent/test_builtin_liteagent.py)、[模型出口审计](substrate/sandbox/test_model_gateway_prompt_audit.py) | 从实际运行进程触发工具，确认服务替身收到调用、工具失败进入轨迹，模型调用数和计量不包含工具 HTTP 请求。取消用例检查隔离进程退出及保留的事件。 |
| Worker、会话与文件写回 | [adapters/workers/](adapters/workers)、[integration/sandbox/](integration/sandbox) | 从公开 Worker 入口验证 ask/edit、写回范围、计量及取消。多轮用例检查同一原生线程的历史、隔离和关闭后的行为。 |
| OPRO | [搜索与最终评估](integration/pipelines/test_opro_search.py) · [轮中恢复](integration/recovery/test_opro_search.py) | 固定 Train、完整文本去重、历史顺序、最早最优和计量复用。 |
| Scope 资源校验 | [Filter 派发](library/common/operators/filter/test_resource_filter_dispatch.py)、[Codex 装配](run/test_codex_filter_binding.py)、[LiteAgent 引用](agents/liteagent/test_scoped_prompt_references.py) | 直接 Recipe 与实验装配都按所选 Target 派发专属规则。Scope 可见文件与启动完整性各自验证。 |
| 狼人杀会话 | [游戏会话用例](examples/werewolf_arena/test_liteagent_conversation.py) | 从游戏会话进入，核对玩家历史接续、跨玩家隔离、回执落盘、关闭和取消后的派发行为。 |
| 子进程启动 | [Codex runner](agents/codex)、[JiuwenSwarm Target](agents/jiuwenswarm)、[连续会话 Worker](adapters/workers/continuous_session/test_continuous_session_jiuwenswarm.py) | 从实际调用方启动脚本。Codex 核对隔离参数、标准输入输出、退出状态和所选二进制。JiuwenSwarm 核对部署路径、运行与查询操作。 |
| 容器入口与角色交接 | [角色交接](adapters/targets/harness/test_runner_role_handoff.py)、[Broker](adapters/broker) | 执行 Broker 生成的命令，核对 Target、Worker ask/edit 的工作区、工具权限、拒绝回执及源码产物。历史镜像验证入口回退。 |
| 冻结身份与恢复 | [JiuwenSwarm 源码 Target](agents/jiuwenswarm/test_source_target.py)、[镜像身份](agents/jiuwenswarm/test_task_profile_identity.py) | 旧记录按原路径和摘要恢复同一产物键，新准备登记 `runtime/run_agent.py`。镜像身份不匹配时在调用模型前失败。 |

## 运行测试

在仓库根目录运行。首次使用时，按[从源码安装](../docs/zh/how-to/install.md#从源码安装)准备开发环境。运行原生后端或容器用例前，先核对对应的[环境要求](../docs/zh/reference/supported-components.md)。

从上表找到目标用例后，用 pytest 的节点名运行它。

```bash
uv run pytest -q tests/agents/codex/test_codex_harness.py::test_pinned_resources_match_inventory
```

要运行整个文件或目录，将命令末尾的节点名换成对应路径。传入 `tests` 会运行全部 Python 测试。追加 `-m unit` 只运行所选范围中显式标记为 `unit` 的用例。

记录运行命令、结果和耗时。若有计划内用例未运行，注明原因。
