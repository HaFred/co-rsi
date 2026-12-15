---
name: corsi-algorithm
description: 为 CO-RSI 评估并接入新的演进算法（Operator、Orchestrator 或完整算法方法）；用于用户要求接入论文算法、移植外部演进策略、排查算法效果无提升或补齐算法所需底座能力与 Benchmark 的场景，覆盖能力评估、规范接入、离线契约测试、Benchmark 对照验证与文档沉淀。
---

# CO-RSI 算法接入

按「能力评估 → 规范接入 → 对齐审计 → 离线契约验证 → Benchmark 效果对照 → 文档沉淀」推进。布局与接口细节见[开发 Co-RSI](../../../docs/zh/how-to/develop-corsi.md#1-新增算法operator-与-orchestrator)，能力与集成清单见[能力与验收清单](references/capability-checklist.md)。

## 工作边界与确认门禁

- 未完成能力评估前，不直接堆砌绕过底座的私有逻辑；算法私有状态机、打分公式与提示词留在 `library/algorithms/<algo>/`，不下沉到 `src/corsi/`。
- **三个强制确认门禁**：
  1. **缺失通用底座能力（分两档处理）**：
     - **阻断性缺口（算法主干无法跑通，或必须修改 `src/corsi/` 通用底座代码）**：暂停直接改内核，列出缺口清单、影响与补齐方案（按 [corsi-design](../corsi-design/SKILL.md) 明确设计与兼容取舍），经用户确认后再由 Agent 按 [corsi-dev](../corsi-dev/SKILL.md) 补齐底座及单测。
     - **非阻断性缺口（不改底座即可用现有机制等价跑通主干闭环）**：以“能先接入先接入”为目标，可按简化方案接入与离线验证，但能力评估结论须如实说明存在待补齐缺口，并在算法 `README.md` 六列表格及[跨算法底座能力缺口登记清单](../../agent-docs/notes/N-20261212-algorithm-substrate-gaps.md)中完整记录。
  2. **缺失合适 Benchmark**：先列出规格（任务、数据源、评分协议），经用户确认后再按 [corsi-adapter](../corsi-adapter/SKILL.md) 接入。
  3. **真实 Benchmark 运行**：Agent 准备对照配置、分项预算估算与执行命令，经用户明确授权后再启动实验并回收结果。
- **严格对齐原则（仅 3 类合法豁免）**：迁移论文或官方实现时，超参、Prompt 模板、上下文/轨迹、控制流、解析重试、聚合与同分裁决、Scope/工具面**必须严格对齐**；仅以下 3 类豁免可写入算法 `README.md` 六列表（`未对齐内容、原论文/官方仓库行为、CO-RSI 现状、原因、对算法效果的影响、如果要对齐需要做的事情`）并标注动作前缀：
  1. `**底座能力补齐**`：框架暂不支持的简化实现（已过阻断门禁或已登记非阻断缺口）；
  2. `**刻意不对齐（隔离契约）**`：会破坏公平对比或反馈隔离（禁止泄露 Test 或把 Validation 逐题反馈/轨迹送入诊断优化；但按 [S-05](../../agent-docs/specs/S-05-evaluation-engine.md)，`Select` / `Gate` 允许使用 Validation 汇总标量分与接纳建议）；
  3. `**Benchmark 补齐**`：独立数据集归属 `corsi-adapter`。
- 不能仅凭单次真跑“涨分”判定接入正确，也不能在未做离线协议核对前直接归因于算法无效。

## 接入流程

### 1. 算法拆解与规范实现

1. **判断接入粒度**：仅替换阶段策略 → 复用通用编排器（`default`、`multi_candidate`、`tree_exploration`、`artifact_group`、`composite`）；需要新种群/树状态或分支调度 → 新增 `Orchestrator` 与专属算子。对照[能力四维评估表](references/capability-checklist.md#一仓库能力四维评估表)区分直接接入、非阻断简化还是阻断性底座补齐。
2. **目录、版本溯源与洁净室实现**：在 `library/algorithms/<algo>/` 组织 `config.py`、`orchestrator.py`（如需）、`operators/<stage>/<name>.py`、`recipe.yaml` 与 `README.md`；可复用通用算子放 `library/common/operators/<stage>/`。参考外部仓库时，在入口模块（`__init__.py` 或 `orchestrator.py`）顶部 docstring 标注仓库地址、版本（`commit SHA` / `tag` / `release`）及核心参考文件路径。算子继承 `src/corsi/contracts/interfaces.py`，在 `normalize_config`/`prepare` 完成装配校验并使用显式 `seed`；**保持算法语义、数学公式与核心 Prompt 协议等价，Python 实现须按 CO-RSI 风格洁净室独立编写（避免逐段照搬引发 openLiBing SCA `copyright` 告警；如确须复用受许可资产须保留原作者版权并附 `LICENSE`，参考 `library/algorithms/skillopt/prompts/LICENSE`）**。
3. **编排、调度与注册**：使用 `runtime` 受管调用与稳定 `key`（`call` / `submit_call` / `search`），通过 `record_candidate`、`commit_candidate_decision`、`finish_selected` 提交证据链。并发校验钩子 `validate_loop(config, loop)` 通过 `resolve_scheduling_config(loop.get("scheduling"))` 校验 `search_frontier` 与 `compute_slots` 配额，并在对照 YAML 同步 `loop.scheduling.quotas.{search,compute}`。Recipe 交付用 `module`/`name`/`config`；正式内置按[集成点速查](references/capability-checklist.md#二仓库内置集成点)登记并同步。

### 2. 对齐审计与第 1 层离线验证

1. **进入测试前审计**：锁定参考仓库地址、版本与核心参考文件后，逐项核对[对齐审计清单](references/capability-checklist.md#三对齐审计清单)；非 3 类豁免偏差须先补齐代码再测试；复杂算法可按 [corsi-review](../corsi-review/SKILL.md) 对照原仓库做只读复核。
2. **离线 UT/ST 与静态预检**：按 [corsi-test](../corsi-test/SKILL.md) 在 `tests/unit_tests/library/algorithms/<algo>/` 与 `tests/system_tests/library/algorithms/<algo>/` 覆盖配置校验、随机确定性、越权拒绝、完整演进闭环、准入/淘汰、预算停止与**轮中中断 + `--resume` 计量复用**；正式内置须同步更新预期内置名单并运行 `tests/unit_tests/kernel/test_registry.py`；对对照 YAML 运行 `corsi doctor --experiment <yaml> --components`。

### 3. 第 2 层 Benchmark 效果对照

按 [corsi-experiment](../corsi-experiment/SKILL.md) 与[正式支持清单](../../../docs/zh/reference/supported-components.md#可用的-benchmark)推进：

1. **前置核对、授权与连通性探测**：只读核对 `.venv`、模型凭据、Docker 与 Broker 私有目录是否就绪；提交同任务、同切分、同模型、同预算对照配置与**分项调用量/预算估算**（分别列 Train、Val、Test 题次与 Worker 次数；对周期性验证的 `offline` 算法核对 `eval_steps` 与 `ceil(N_train / batch_size)` 对齐），获授权后先执行 `corsi doctor --experiment <yaml> --components --deep --image corsi-corsi:latest --probe-model --model-ref target.adapter.config`。
2. **冒烟与正式对照**：先跑小规模冒烟（参考规模：Train 4 / Val 2 / 1 轮），确认 `prepare → run → report`、产物完整且**核对 Target 执行记录确认新演化候选资源被实际加载/调用**；随后启动**仅针对 `Baseline` vs 新算法**的正式公平对照（先检查同模型、同切分、同初始快照的本地 Baseline 是否可复用，新建建议采用算法无关目录如 `local_runs/<case>/<variant>-baseline`，分别列账 Target 推理与 Worker 开发消耗）。
3. **效果排查顺序**：若无提升或回退，依次核对：① 协议还原度（Prompt、反思上下文、步长、准入阈值、历史顺序与去重）→ ② 候选资源是否实际生效于 Target → ③ 实验设定与饱和度；如实记录效果边界，不强行调参粉饰结论。

### 4. 文档与资产沉淀（提交前硬门禁）

只要完成离线验证、准备提交代码或阶段性交付（即便真实 Benchmark 因模型服务/外部环境暂缓），提交前都须按 [corsi-doc-writing](../corsi-doc-writing/SKILL.md) 更新 `library/algorithms/<algo>/README.md`（须含 **「算法简介与演进对象」专节**〔来源与参考仓库 `commit SHA`/`tag`、原理流程、成本/调用估算公式及 RSI 对象到 `Scope`/`Target`/`Worker` 映射〕、**「使用」专节**〔接入方式、数据切分/Worker 能力/Scope 三类前置约束、`doctor`/`run`/`run --resume`/`report` 命令、成功与淘汰判定、对照配置〕、**「与原论文/官方仓库未完全对齐项」专节**〔六列表 + 同步 `N-20261212-algorithm-substrate-gaps.md`〕及 **「合理适配说明」**）；正式内置同步 `docs/{zh,en}/reference/`、`examples/<case>/variants/` 与 `tests/unit_tests/plugins/rsi_lab/test_rsi_lab.py`、`scripts/ut_selection.json`，并核对 `.py` 改动符合[Python CodeCheck 规则](../../rules/python-codecheck.md)。交付时说明算法信息与参考基线、能力评估结论、接入范围、两层验证结果与资产同步状态。
