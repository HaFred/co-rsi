---
title: 跨算法底座能力缺口登记清单
author: zhouguangliang
author_email: zhouguangliang5@huawei.com
type: N
id: N-20261212-algorithm-substrate-gaps
modules:
- operator-library
- orchestration
- harness-integration
files: []
status: active
---

# 跨算法底座能力缺口登记清单

本清单汇聚各演进算法接入 CO-RSI 时发现的**通用底座能力缺口**（即算法 `README.md` 未对齐表中标注为 `**底座能力补齐**` 的项目），用于识别多算法共性瓶颈并驱动统一的底座升级。

## 维护规则

1. **接入即登记/认领**：每当通过 `corsi-algorithm` 接入新算法且其未对齐表中出现 `**底座能力补齐**` 时，必须在收尾前检查本表——已有同类缺口则将新算法追加到「涉及算法」列，否则按序号递增新增一行。
2. **共性立项触发**：同一缺口关联到 **≥ 2 个算法**时，状态自动升级为 `建议立项`，作为底座迭代的优先输入。
3. **补齐后回填消项**：底座补齐并合入主干后，将状态改为 `已补齐`，并按「涉及算法」列逐一评估是否移除各算法中的临时简化。

## 底座缺口总表

| 缺口 ID | 所属底座模块 | 涉及算法 | 缺失能力与效果影响 | 当前临时简化 | 建议补齐方案 | 状态 |
| --- | --- | --- | --- | --- | --- | --- |
| `GAP-001` | `harness-integration` | `evo_harness` | **任务前独立 Skill Selector 与 Eager Prompt Injection**：每道题执行前按任务描述筛选相关技能子集，并将选中技能正文直接拼入 Solver system prompt（Train/Val/Test 一致）。缺少该能力时，单轮无工具任务（`max_turns=1`）、弱模型或技能库膨胀（20+ 条）场景下懒加载容易漏读技能，削弱演进收益。 | 依赖 `LiteAgent` 内置 `rails/skills.py` 暴露摘要列表，由 Solver 自主调用 `read_skill` 懒加载。 | 在 `LiteAgent`（及通用 Target Harness 适配层）的 `skills` Rail 增加可选 `injection_mode: eager_select` 与 Selector 模型配置，纳入 Target 计量与快照身份约束。 | 待观察 |
| `GAP-002` | `evaluation` / `harness-integration` | `evo_harness` | **Train 公开通道导出 Solver 完整对话态（In-Context Continuation）**：允许反思算子直接延续 Solver 刚完成该题的多轮对话上下文追问反思，保留完整推理链与长文档上下文。缺少该能力时，压缩事件级 `trace` 会丢失部分中间推理与长上下文细节。 | Target 与 Worker 解耦，反思算子消费归档后的压缩轨迹与公开反馈做独立 LLM 调用。 | 扩展 Target/评估归档在 Train 公开反馈中可选导出脱敏后的完整 Solver 对话 `messages`，供受管 Worker 直接续接多轮反思（严守 Val/Test 隔离）。 | 待观察 |
| `GAP-003` | `orchestration` / `evaluation` | `arbor` | **`Optimize` 阶段内受管 `TrainProbe` 与多轮自测修复闭环**：允许 Executor（Optimize 算子）在单次尝试的隔离工作区内自主触发小样本冒烟或完整 Train 试跑，根据真实运行报错与输出迭代修复实现后再提交候选。缺少该能力时，复杂源码改动单次编译/运行失败率偏高，需退化为跨轮 `needs_retry` 重试，增加额外编排轮次。 | `Optimize` 仅负责产出单次候选快照，之后由内核依次执行 `Filter`、可选 `smoke_eval_size` 预筛与全量 `Train` 评估；失败节点标记为 `needs_retry` 并在后续轮次基于已有 `code_ref` 快照重试。 | 将现有 `FilterContext.probe` 的受管 `TrainProbe` 能力按需扩展至 `OptimizeContext`（含次数上限、长时进度回传与统一计量），严禁接触 Validation/Test。 | 待观察 |
| `GAP-004` | `orchestration` / `kernel-runtime` | `arbor` | **长生命周期受管 Agentic Coordinator 协议与跨轮上下文压缩**：允许编排层的规划智能体在跨轮持久会话中自主调用框架受管工具（查看树/源码、派发并发 Executor、触发验证门禁与剪枝），同时原生支持上下文压缩、`--resume` 检查点恢复与精确计量。缺少该能力时，Coordinator 需拆分为确定性编排器驱动的分阶段结构化调用，缺少自主多轮按需查码再决策的即兴灵活性。 | 由确定性 `ArborOrchestrator` 维护持久化 `IdeaTree`（随 `commit_round` 归档），按六步循环分阶段调用 `ArborCoordinator`（`plan`/`distill`/`propagate`/`decide`）完成结构化推理与树更新。 | 在编排运行时扩展支持受管工具回调、会话压缩与检查点重放的长生命周期 Agentic Coordinator 执行原语。 | 待观察 |
