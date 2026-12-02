---
id: F_20261201_1709_split-test-ownership
title: 演进框架测试归属与 Paper seed 迁移
type: F
created: '2026-12-01'
designs: []
design_note: 用户通过工作流新增要求确认测试和资源归属。
modules:
- tests
- src/corsi/orchestration
- examples/paper_refinement
files:
- src/corsi/orchestration/recipe.py
- src/corsi/kernel/recipe.py
- tests/run/test_evolution_recipe_binding.py
- tests/orchestration/test_filter_input_binding.py
- examples/paper_refinement/recipe.yaml
- pyproject.toml
- tests/support/recipe_components.py
- tests/library/conftest.py
- tests/substrate/solver_snapshot.py
- tests/integration/packaging/test_agent_package.py
- tests/plugins/rsi_lab/test_rsi_lab_docker.py
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
---

# 演进框架测试归属与 Paper seed 迁移

算法的阶段绑定和策略由 Recipe 与算子模块测试验证。Benchmark 模块验证数据准备和评分，Harness 及适配器验证资源交付、执行与清理。输入准备、角色绑定和 Scope 各保留代表性用例。发布研究的测试只检查实际声明的研究条件、配额和路径。

来源运行按已提交的选版准备新输入。归档与准备测试验证资源字节、执行位、来源及完整 Target 身份，报告和恢复测试各自核对输出与用量。保留的选版集成场景会检查恢复后 Test 实际收到的指令或 Skill 是否来自归档选中的候选。不同算法的相同交接共用代表场景。

集成辅助随主要消费者维护。Paper seed 的 12 个文件与迁移前 Git blob 一致，由正式 Recipe 和 wheel 加载。独立安装的 Paper 用例通过裸模块名加载复制的 Worker。

## 验证与遗留

返修以 `2e29002b` 为基线。全仓收集从 3,364 项降至 3,238 项。集成节点从 585 降至 572，本次保留的三个更名节点沿用原有用例，无新增集成场景。对照 `b136a479` 的 591 项及 develop `e83d9ae` 的 587 项，差异包含此前的测试迁移。

用 `PYTHONPATH="$PWD/src:$PWD" .venv/bin/python -m pytest -o addopts= -q -ra` 定向验证 `tests/run`、Recipe 阶段、算法、适配器、报告与研究配置，以及代表性公开执行和恢复。去重后 384 项通过，3 项按原环境条件跳过，0 项失败，2,851 项仅收集。真实 Docker Worker 编辑验证了可写和只读文件、回执及资源清理。真实 JiuwenSwarm Task、Codex 双容器交接和外部编辑器容器入口仍缺本轮运行环境。本轮模型请求均由本地替身承接。

此前在 `b136a479` 同环境复现过 7 个失败，涉及 CLI checkpoint、RRSI 初始化和 HTTP 内容过滤。返修未重跑这些路径。此前的仓外 wheel 验证适用原测试版本，返修未重跑仓外安装。
