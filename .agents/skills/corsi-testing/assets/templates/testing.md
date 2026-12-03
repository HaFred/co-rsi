---
id: <稳定标识>             # 有 D/SDD 时沿用设计标识，无 D 时填写交付主题短名。
title: <转测文档标题>      # 与下方 H1 保持一致
slug: <kebab-slug>        # 关联设计的 slug 或独立交付主题短名
status: draft             # draft|in-review|changes-requested|in-testing|completed|failed|rejected
stage: testing            # Independent testing document stage, outside the design lifecycle
author: null              # Filled from the repository Git identity on creation.
author_email: null        # Filled together with author.
reviewers: []             # Fill actual reviewers when review starts; never invent approval
created: YYYY-MM-DD
updated: YYYY-MM-DD
version: 1                # 每完成一轮评审 +1
domain: core              # memory|scheduler|messaging|protocol|harness|security|observability|core|tooling
design-id: null           # 有关联设计时填写实际 D 或 SDD 标识。
test-type: functional     # functional|integration|e2e|performance|security|regression
tags: []
related: []              # Related designs; both D-prefixed and legacy SDD IDs are supported
# ↓↓↓ 进入测试 / 完成时按生命周期补充 ↓↓↓
# approved-date: YYYY-MM-DD       # status 变 in-testing 时
# completed-date: YYYY-MM-DD      # status 变 completed 时
# implementation:                 # 关联实现的代码定位
#   status: not-started           # not-started|in-progress|shipped|partially-shipped|abandoned
#   repos: []                     # 实现所在仓库名 / URL 列表
#   prs: []                       # 完整 PR URL 列表
#   commits: []                   # commit URL 或 repo@sha
#   tracking:                     # 开发仓 issue / epic URL
---

# <转测文档标题>

## 1. 转测范围

<本次转测的功能范围，实际依据的需求、Design、Spec、Note 或 PR。说明哪些功能点纳入转测、哪些排除。>

## 2. 测试环境

<测试环境配置、依赖服务、数据准备等。包括：
- 环境类型（开发 / 预发 / 生产灰度）
- 依赖服务版本
- 测试数据准备方式
- 特殊配置项>

## 3. 测试策略

<根据实际范围选择测试方法、测试层级和覆盖要求，不自行设定统一指标。包括：
- 测试层级（单元 / 集成 / E2E）
- 测试方法（黑盒 / 白盒 / 灰盒）
- 验收约定了覆盖率或自动化比例时，列出指标和依据>

## 4. 测试用例

### 4.1 功能测试

| 用例编号 | 用例描述 | 前置条件 | 操作步骤 | 预期结果 | 优先级 |
|---|---|---|---|---|---|
| TC-001 | <描述> | <条件> | <步骤> | <预期> | P0/P1/P2/P3 |

### 4.2 非功能测试

<性能、安全、兼容性等测试用例。有对应验收要求时填写。>

### 4.3 边界与异常测试

<边界值、异常输入、容错等测试用例。>

## 5. 测试结果

执行中逐例登记，复测追加新行。本轮摘要按同一目标版本和轮次从下表汇总；仅准备转测资料时，用例标为未执行。

- 目标版本与执行时间：〈候选版本；单次执行填日期，多轮执行分别填本轮起止时间〉
- 本轮执行：通过 〈数量〉项，失败 〈数量〉项；阻塞 〈数量〉项，未执行 〈数量〉项
- 沿用已有证据：〈数量〉项；待重验：〈数量〉项

| 用例 ID | 被测版本与环境 | 日期与证据来源 | 实际观察 | 状态 | 证据或阻塞原因 |
|---|---|---|---|---|---|
| TC-001 | 〈候选版本、依赖〉 | 〈实际日期或轮次；本轮执行 / 沿用证据及其原版本 / 待重验〉 | 〈观察结果〉 | 通过 / 失败 / 阻塞 / 未执行 | 〈命令、报告或待满足条件〉 |

按本轮目标版本分别统计执行结果和沿用证据。展示通过率时注明轮次、分子和分母。沿用旧证据时，说明版本差异及原环境和断言仍适用的依据。

### 证据适用范围与重验条件

<引用实际证据对应的候选版本、环境/依赖、真实入口、记录路径和已证明范围。
模型/用户可见输出与文件/数据库/进程副作用分别列证据；回放注明模拟边界和独立预期来源。
说明哪些代码、配置、协议、fixture 或环境变化使结论需要重验；未执行或未核实的新候选填写待重验。>

### 覆盖与资料可信度

<分别说明资料/用例已盘点、链路已理解、候选已检视及场景已执行验证的范围。
引用资料版本，列出推断、待核实/待重验、排除项与理由；关键链路或环境缺口对应具体后续入口，不用已整理用例数代替实际通过结果。>

## 6. 缺陷清单

<测试过程中发现的缺陷。>

| 缺陷编号 | 严重程度 | 描述 | 状态 | 关联用例 | 修复依据与复测结果 |
|---|---|---|---|---|---|
| BUG-001 | 致命/严重/一般/提示 | <描述> | 新建/修复中/已修复/延期 | <用例编号> | <相关 Note、修复记录或回归证据，复测轮次及结果> |

## 7. 风险与遗留

<测试过程中发现的风险、遗留问题及后续计划。>

## 8. 转测结论

<转测是否通过，签字确认。在 status 变为 completed 或 failed 时填写。>

- **结论：** 待验证 / 通过 / 不通过 / 有条件通过
- **条件（如有）：** <需满足的附加条件>
- **确认依据：** <实际确认人、日期及记录；尚未确认时填待确认>

## 9. 评审记录 (Iteration Log)

<每完成一轮评审追加一行，与 frontmatter 的 version 同步。>

| 轮次 | 日期 | 版本 | 评审人 | 结论 | 主要修改/讨论 |
|---|---|---|---|---|---|
| 1 | YYYY-MM-DD | 1 | @reviewer | changes-requested | <要点> |

## 10. 参考与关联设计

<引用关联模块 Design、Spec、相关 Note、实际实现版本和证据，沿用历史设计的原标识。>
