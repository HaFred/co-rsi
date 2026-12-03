---
name: corsi-design
description: 在 CO-RSI 分析职责、契约和兼容取舍，确认方案并维护模块 Design；实际交付、测试和经验记录由 corsi-dev 处理。
---

# corsi-design

1. 从[模块地图](../../agent-docs/README.md)定位代码、既有设计和 Spec。按[因果流程与资料可信度](../corsi-dev/references/context-and-flows.md)追踪生产者、事实所有者、消费者及恢复时实际读取的记录。
2. 从一个具体场景说明目标、边界、备选方案和代价。写明入口、触发条件、可观察结果、失败与兼容影响，按[行为证据](../corsi-dev/references/behavior-evidence.md)定义验收。目标方案和待核实假设在方案讨论或交接中单列。
3. 需要取舍时交给实际评审者或用户确认，保存对开发有影响的确认结论、待决项和验收条件。用户只要求设计时交付方案，包含开发时交给 corsi-dev。
4. 用[自带写作指南的 Design 模板](assets/templates/design.md)记录所属模块的当前机制，按[生命周期](references/lifecycle.md)维护。交接前用[逐文件校验](references/document-metadata.md#逐文件校验)核对元数据与引用，并确认实际归属。

## D / S / N 公共写作要求

本地引用使用相对链接，指向本仓 Git 跟踪且可访问的文件；从模板或其他文档复制链接后，按目标文档位置重新计算路径。外部来源使用稳定的 HTTP(S) URL。

完成正文后删除填写说明、占位内容和不适用的空章节，核对文档与当前代码的对应关系，以及图、表、示例和正文中的角色、状态、条件是否一致。

写作收尾执行[逐文件校验](references/document-metadata.md#逐文件校验)，检查范围及需人工核对的内容见该说明。
