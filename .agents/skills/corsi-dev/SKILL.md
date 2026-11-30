---
name: corsi-dev
description: 在 CO-RSI 落实已确认方案或明确修复，执行行为验证并更新受影响的契约与开发记录。
---

# corsi-dev

阅读受影响的 AGENTS.md、实现、测试和当前 spec，确认验收场景、改动边界和消费者。方向变化交回 [corsi-design](../corsi-design/SKILL.md)。
默认在对话中维护开发计划。需要保存或跨会话跟踪时，可在本地任务工作目录写计划文件。只有用户明确要求由仓库维护时，才在仓库受版本控制的文档中创建或更新计划。按[开发计划指南](references/feature-development-plan-guide.md)优先续写同一交付目标的已有计划。

- 按[行为证据](references/behavior-evidence.md)从本次改动及受影响的调用路径确定验收范围，只运行断言合起来足以覆盖该范围的最小用例集合。优先复用已有用例，缺少覆盖时补充断言或用例。核对实际结果，交接已验证和尚未验证的范围。
- 独立交付的特性创建或续写 F，首次实施中的调试随该特性交付。修复已有能力的独立缺陷时，按[开发记录规则](references/development-memory.md)判断是否创建或续写 B；同一规则说明 S 的新建与原地修订条件。修改 Harness 时遵循 [CO-RSI Harness 模块规范](../../../src/corsi/agents/AGENTS.md)。
- 已确认设计的开工、交付及归档按 [生命周期](../corsi-design/references/lifecycle.md) 维护。
- 按 [文档维护规则](../corsi-design/references/document-metadata.md) 同步本次写入或迁移的受管文档。

交给检视的材料包括实际改动、契约影响、实施偏差、证据和遗留。需要转测文档时，同步目标版本、运行环境和适用范围给 [corsi-testing](../corsi-testing/SKILL.md)。
