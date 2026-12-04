---
id: S-36-games
type: S
title: 统一游戏执行、私有练习与回放
author: guoyork
author_email: yongkang_guo@pku.edu.cn
modules: [werewolf-arena, rsi-lab, operator-library, run-entry]
files:
- src/corsi/adapters/targets/games/game.py
- src/corsi/adapters/targets/games/kitchen.py
- adapters/benchmarks/games/kitchen/benchmark.py
- adapters/benchmarks/games/tasks.py
- src/corsi/adapters/targets/games/practice.py
- src/corsi/adapters/workers/isolated/cli.py
- library/common/operators/optimize/private_artifact.py
- library/common/orchestrators/artifact_group.py
- plugins/rsi-lab/tools/rsi_lab_game.py
---

# 统一游戏接口

沿用[狼人杀场景设计](../designs/D-20261123-werewolf-arena/design.md)与[插件设计](../designs/D-20261123-rsi-lab/design.md)的职责，正式资源与评分由 `adapters/benchmarks/games/<游戏>/` 维护，执行由 `corsi.adapters.targets.games` 下的对应 Target 维护，共用执行、练习、归档和读取能力。来源与验证见[迁移记录](../notes/N-20261203-games-migration.md)。

## 执行与评分

`context/game.json` 声明 corsi-game/1、game_id、实现和玩家策略。每个正式 Target 负责引擎协议和结果身份检查，可直接调用共享的快照物化、受管执行与回放发布操作。确认进程范围关闭后才能发布回放。俄罗斯方块的正式 Target 通过模块级操作执行，导出描述仍指向原有实现入口。失败、截断或身份不符不能产生完整评分。纯本地游戏声明实际零模型调用，狼人杀汇总已观测的调用，未知计数保持不完整。

游戏配方以 `use: tank`、`use: tetris`、`use: werewolf` 或 `use: kitchen` 绑定库中的 Benchmark。共享 `GameBenchmark` 准备 v2 任务，具体实现通过统一 `grade` 对已关联的执行结果评分。需要比较各席策略的 Test 世界按既定玩家顺序轮换全部席位。GameBenchmark 支持显式 train/val/test 种子列表，列表须非空、无重复且互不重叠，公开自测种子不能进入正式留出集。世界种子取任务输入，群体种子仅安排座位。artifact_group 的 evaluation_seed 可固定跨轮座位；省略新增配置时保留原配置规范化结果。report_train 和 showcase 默认关闭，启用时在既有受管调用和 Journal 键下提交，恢复复用原随机展示种子与结果。Test 只评估最终选中版本，不用于选择。

Kitchen 的两种变体共用引擎与 6300 拍评测协议。正式任务和赛果必须显式声明 `lineup`。Target 在开局前核对任务声明与所选变体，验证引擎返回的规则版本、种子、终态、席位与策略摘要。评分器核对任务与赛果的声明均匹配所选变体。练习和独立展示通过游戏接口按所选实现装配阵容。`team` 从四个策略文件加载四席并轮换 Test 席位，各角色可提交相同内容。`self-play` 从同一个策略文件启动四席，任意席位故障时该场得分和完成度归零。配方通过 `target.context` 将引擎、规则与回放模板和案例策略一起冻结。

## 私有练习

Tank、Tetris 和 Kitchen 的优化配方在私有 JiuwenSwarm Worker 注册 `benchmark_practice`。模型调用经过 `BenchmarkTool.invoke` 进入宿主持有的练习服务，训练程序通过共享 Python 客户端进入同一服务。两条路径共用角色、阵容、禁用种子、截止时间和调用预算。Kitchen 自对弈使用当前提交策略填充四席，返回请求席位的观察与动作。导出快照保留手动试跑入口。正式 Target 与 Benchmark 可独立执行。

PrivateArtifactAgent 仅给 Worker 本人可编辑策略、公共 context 和本人历史。对手阵容保留在监督端；练习返回本人观察、动作和结果，不能返回对手源码或全知轨迹。运行上下文传递实际 Validation/Test 种子，服务拒绝这些种子。每轮新建 Worker；Linux root 监督端分配独占 UID，Landlock 限制文件访问，未确认进程关闭则失败。该执行方式需要专用游戏镜像，普通宿主 process 不承诺 UID 隔离。

交付完成后允许记录停止状态的本人源码与日志；此留证钩子不改变候选，后续仍执行 Scope 导入、Filter 与 Gate。Agent 放置的证据符号链接不能由监督端跟随读取。

## 回放

Run 层安排展示赛并持有展示种子。游戏 Target 执行对局，播放器读取已提交的回放。

manifest 是发布完成标记，记录快照、游戏、任务、种子、split/purpose、大小与 SHA256。页面只读已提交回放；当前正式 selected_version 优先，兼容旧归档身份字段。独立 showcase 优先于评分对局，不进入成绩卡。API 拒绝版本改变、越界、符号链接及摘要不符的回放。

容器摘要同步只传输当前保留版本的完整回放；支持串行晋升和群体/树提交。前端只从回放 HTML 提取 JSON，执行代码来自插件自带播放器，在 allow-scripts 的独立 iframe 中通过 MessageChannel 交接。切换实验或离开游戏页使旧请求失效并关闭端口。

## 兼容与范围

新接口用于新运行；已冻结的游戏和评分身份不改写。正式版 LiteAgent 命名、轮间热修复、图表缩放、用量和刷新频率继续保留。不迁入开发版的每席不同算法子运行编排或 CANN 变化。狼人杀真实三后端调用及四种游戏专用镜像尚需对应环境验收，不以离线替身证明实网可用。
