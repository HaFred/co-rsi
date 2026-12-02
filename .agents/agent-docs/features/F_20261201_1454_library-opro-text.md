---
id: F_20261201_1454_library-opro-text
title: 算法库布局与 OPRO 文本搜索
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
created: '2026-12-01'
updated: '2026-12-01'
designs: []
design_note: 在实施交接中批准了九项方案和验收要求，未指定独立 D 文件。
modules:
- library/common
- library/algorithms
- library/domains
- src/corsi/orchestration
- src/corsi/checkpoint
- plugins/rsi-lab
files:
- library/common/orchestrators/multi_candidate.py
- library/algorithms/opro/recipe.yaml
- library/algorithms/opro/orchestrator.py
- src/corsi/orchestration/runtime.py
- tests/integration/pipelines/test_multi_candidate.py
- tests/integration/pipelines/test_opro_search.py
- tests/integration/recovery/test_opro_search.py
---

# 算法库布局与 OPRO 文本搜索

把通用策略、算法专用策略和场景资源放回各自的实现目录，避免公开 Recipe 依赖同一策略的多份实现。GEPA、ACE、AHE、OPRO 和 RRSI 各自维护默认 Recipe。Paper 和 CANNBench 的任务规则随场景维护。

OPRO 用同一批 Train 任务比较从初始快照派生的完整文本，低分候选也能为下一轮提供证据。通用多候选沿用 Gate，候选 Train 由现有开关控制。返修撤去独立的强制评分清单，保留稳定评估键与恢复时复用已提交分数的行为。退役的 `batch` 冻结运行沿用创建版本。 [算子](../specs/corsi/S_08_basic-operators.md) · [编排](../specs/corsi/S_21_orchestration.md) · [装配](../specs/corsi/S_11_recipe-assembly.md)

## 验证与遗留

首次实施验证包括两轮 OPRO、三种候选 Train 配置、评分提交后的恢复和留出 Test。仓外安装验证通过公开 Recipe 运行和恢复 OPRO，本地模型请求由回环替身承接。历史分批结果与原文件对应关系保留于 `b136a479` 的同名文件。当前测试归属和复测见 [测试归属记录](F_20261201_1709_split-test-ownership.md)。
