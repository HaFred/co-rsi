---
name: corsi-dev
description: 在 CO-RSI 落实已确认方案或明确修复，执行行为验证并更新当前设计和契约并按需维护 Note。
---

# corsi-dev

阅读受影响的 AGENTS.md、实现、测试和当前 spec，确认验收场景、改动边界和消费者。方向变化交回 [corsi-design](../corsi-design/SKILL.md)。
默认在对话中维护开发计划。需要保存或跨会话跟踪时，可在本地任务工作目录写计划文件。只有用户明确要求由仓库维护时，才在仓库受版本控制的文档中创建或更新计划。按[开发计划指南](references/feature-development-plan-guide.md)优先续写同一交付目标的已有计划。

- 按[行为证据](references/behavior-evidence.md)从本次改动及受影响的调用路径确定验收范围，只运行断言合起来足以覆盖该范围的最小用例集合。优先复用已有用例，缺少覆盖时补充断言或用例。核对实际结果，交接已验证和尚未验证的范围。
- 按[生命周期](../corsi-design/references/lifecycle.md)更新受影响的 [Design](../corsi-design/assets/templates/design.md) 与 [Spec](assets/templates/spec.md)，按长期价值创建或续写 [Note](assets/templates/note.md)。模板内含各自的写作指南，共同遵循 [D / S / N 公共写作要求](../corsi-design/SKILL.md#d--s--n-公共写作要求)。修改 Harness 时遵循 [CO-RSI Harness 模块规范](../../../src/corsi/agents/AGENTS.md)。
- 按[逐文件校验](../corsi-design/references/document-metadata.md#逐文件校验)检查本次写入或迁移的受管文档，手动修订问题后重验。

交给检视的材料包括实际改动、契约影响、实施偏差、证据和遗留。需要转测文档时，同步目标版本、运行环境和适用范围给 [corsi-testing](../corsi-testing/SKILL.md)。
