---
author: zhangzhongteng
title: CO-RSI 开发 Skill 与完整 UT 作业
modules: [.agents/skills, tests]
files: [.agents/skills/corsi-design/scripts/sync_documents.py, tests/reports/test_experiment_pair.py]
designs: []
design_note: 按设计会话确认的六步方案实施，仓内无独立 D 文件。
id: F_20261127_1053_skill-governance-and-unit-ci
type: F
author_email: zhangzhongteng1@huawei.com
---

# CO-RSI 开发 Skill 与完整 UT 作业

开发与转测交接由五个 `corsi-*` Skill 路由。本地验收覆盖 tests 下全部 pytest 和 Node 测试。实施以 `3555d8c1` 为基线。

## 1 文档维护和测试入口

五个开发 Skill 统一前缀，迁移脚本、模板、索引和历史正文中的引用。开发记录按改动影响选择 F、B 与 S，设计及其归档按方案影响修订。普通同步保留本地转测稿的字节内容，显式写入转测稿时仍可填写作者。临时树新增一份 F 时只有总索引与 F 索引更新。清除探针后重复同步，受管文件字节一致。

维护者通过[测试导航](../../../tests/README.md)按行为选择验证入口。下表计时范围为 unit marker 子集。

## 2 测试修整与断言承接

原始基线因已退出的迁移模块和组件源码摘要 API 出现三个收集错误。移除失效用例后，修齐注册发现、轮次接口、诊断有效请求和本地 QA 评分夹具的 25 个既有失配，形成可运行的耗时基线。

| 原场景 | 当前验证入口 |
| --- | --- |
| 旧迁移驱动的资源演进、最终审计、续跑与迁移 | [当前资源演进场景](../../../tests/integration/experiments/test_resource_evolution.py) 保留相应行为。原混合文件继续检查实际 Docker 任务加载资源和模型用量约束。 |
| 源码摘要决定续跑绑定 | 当前[配方身份回归](../../../tests/integration/assembly/test_recipe_assembly.py) 覆盖源码变化后绑定保持可用。诊断与 Optimize 的内容预算断言仍由原混合文件执行。 |
| 成对报告测试每例运行主机探测 | 11 个修改已准备归档的用例复用 `configuration_checks`，继续通过真实配置、报告和归档入口执行评分条件与拒绝断言。公开准备和 CLI 错误用例仍执行主机探测。 |
| 多轮与真实恢复 | Default、Population、ACE、AHE 的策略验证保留。另执行了 epoch 尾批、实际进程死亡及高级配方恢复场景，共 8 项通过。 |

## 3 同环境结果

macOS arm64 27.2.1、Python 3.13.18、pytest 9.2.0、uv 0.13.9。复用主检出虚拟环境，从候选工作树加载源码。四轮均收集 3311 项、选择 1095 项、通过 1092 项，3 项因缺少 `paper-tex:min` 镜像跳过，跳过身份一致。

| 运行 | 墙钟秒 | 11 个成对报告用例合计秒 |
| --- | ---: | ---: |
| 修复后基线 | 38.12 | 6.40 |
| 候选 1 | 34.82 | 1.31 |
| 候选 2 | 36.91 | 1.59 |
| 候选 3 | 35.82 | 1.50 |

本机新临时环境的锁定依赖安装成功。本地 tests 全目录 15 分钟目标须以 Python 和 Node 全套结果核验。
