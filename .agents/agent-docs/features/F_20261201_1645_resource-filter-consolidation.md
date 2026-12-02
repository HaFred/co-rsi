---
id: F_20261201_1645_resource-filter-consolidation
title: ResourceGuard 与 AHE Filter 收敛
type: F
created: '2026-12-01'
designs: []
design_note: 用户在工作流设计会话确认职责、装配与验证条件。
modules:
- library/common/operators
- library/algorithms
- src/corsi/orchestration
- src/corsi/run
files:
- library/common/operators/filter/resource_guard.py
- library/algorithms/ahe/operators/filter/ahe_manifest_filter.py
- library/common/orchestrators/multi_candidate.py
- src/corsi/orchestration/operators.py
- src/corsi/run/evolution.py
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
---

# ResourceGuard 与 AHE Filter 收敛

通用 ResourceGuard 统一校验实际变更与候选内容，AHE Filter 复用该检查并核对编辑器声明。目录归属按资源规则的维护者确定，后端绑定负责交付后端资源校验。对比参考随归档和已提交裁决保存，避免恢复时改用不同的候选集合。

旧 Recipe 新建运行时应使用当前注册绑定，旧冻结 Filter 继续由创建它的 CO-RSI 版本恢复。 [基础算子](../specs/corsi/S_08_basic-operators.md) · [编排接口](../specs/corsi/S_21_orchestration.md)

## 验证与遗留

实施时通过 Filter、AHE 声明核对、OPRO 和多候选去重，以及中断恢复与制品组的独立分支检查。制品组分支验证曾发现缺失历史快照，补齐后能在移走原归档的情况下继续运行。仓外 wheel 加载 AHE、OPRO 和 Paper 的实际绑定，并使用本地模型替身完成运行与恢复。容器 AHE 仍依赖指定镜像。历史验证及断言映射保留于 `b136a479` 的同名文件。 [本轮复测](F_20261201_1709_split-test-ownership.md)
