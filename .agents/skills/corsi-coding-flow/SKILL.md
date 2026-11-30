---
name: corsi-coding-flow
description: 路由 CO-RSI 的设计、开发、检视和转测文档工作，并维护阶段交接。
---

# corsi-coding-flow

根据用户目标、已有方案和当前进度选择入口。用户只要求设计时，在方案交接处结束。

```text
已有确认方案或开发任务明确 → corsi-dev
存在待决取舍 → 与用户确认进入设计 → corsi-design → 方案确认后进入 corsi-dev

corsi-dev → corsi-review → 交付
    └─────→ corsi-testing（按需编写转测文档）

corsi-review 发现实现偏差 → 回到 corsi-dev
corsi-review 发现方案缺口 → 回到 corsi-design
```

选择[直接开发](../corsi-dev/SKILL.md)或[先设计](../corsi-design/SKILL.md)时，先核对已有方案和当前契约能否确定模块职责、预期行为及兼容方式。模块职责、行为或兼容方式仍有待决定时，说明选项及其影响，由用户确认是否进入设计。

- 已确认的跨模块修改：修正已确定的注册名，同步 YAML 和直接消费者。直接进入开发并验证配方装配。
- 存在恢复语义取舍：旧归档中的已提交步骤应沿用原结果还是重新执行，且现行契约未规定该场景。先说明对结果复用、重复调用和计量的影响，确认后进入设计。

设计交给开发时提供确认结论、方案标识（如有）、受影响契约、可观察的验收条件和待决问题。

开发完成后由 [corsi-review](../corsi-review/SKILL.md) 核对固定范围内的实现、契约和验证证据。实现偏差回开发，目标方案缺口回设计。
需要独立转测资料时使用 [corsi-testing](../corsi-testing/SKILL.md)，交接设计验收条件、目标版本、环境、已覆盖范围及待重验条件。

仓库级限制见 AGENTS.md。文档分工、作者和同步入口见 [文档维护规则](../corsi-design/references/document-metadata.md)。
