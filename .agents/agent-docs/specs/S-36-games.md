---
id: S-36-games
type: S
title: 统一游戏执行、私有练习与回放
author: guoyork
author_email: yongkang_guo@pku.edu.cn
modules: [werewolf-arena, rsi-lab, operator-library, run-entry]
files:
- src/corsi/adapters/targets/games/game.py
- src/corsi/adapters/targets/games/benchmark.py
- src/corsi/adapters/targets/games/practice.py
- src/corsi/adapters/workers/isolated/cli.py
- library/common/operators/optimize/private_artifact.py
- library/common/orchestrators/artifact_group.py
- plugins/rsi-lab/tools/rsi_lab_game.py
---

# 统一游戏接口

沿用[狼人杀场景设计](../designs/D-20261123-werewolf-arena/design.md)与[插件设计](../designs/D-20261123-rsi-lab/design.md)的职责，游戏规则与评分随案例维护，共用执行、练习、归档和读取能力。来源与验证见[迁移记录](../notes/N-20261203-games-migration.md)。

## 执行与评分

`context/game.json` 声明 corsi-game/1、game_id、实现和玩家策略。Game.prepare/finish 负责任务协议及身份检查；GameTarget 物化指定快照、受管执行并检查进程范围关闭后发布产物。失败、截断或身份不符不能产生完整评分。纯本地游戏声明实际零模型调用，狼人杀汇总已观测的调用，未知计数保持不完整。

GameBenchmark 支持显式 train/val/test 种子列表，列表须非空、无重复且互不重叠，公开自测种子不能进入正式留出集。世界种子取任务输入，群体种子仅安排座位。artifact_group 的 evaluation_seed 可固定跨轮座位；省略新增配置时保留原配置规范化结果。report_train 和 showcase 默认关闭，启用时在既有受管调用和 Journal 键下提交，恢复复用原随机展示种子与结果。Test 只评估最终选中版本，不用于选择。

## 私有练习

PrivateArtifactAgent 仅给 Worker 本人可编辑策略、公共 context 和本人历史。对手阵容保留在监督端；练习返回本人观察、动作和结果，不能返回对手源码或全知轨迹。运行上下文传递实际 Validation/Test 种子，服务拒绝这些种子。每轮新建 Worker；Linux root 监督端分配独占 UID，Landlock 限制文件访问，未确认进程关闭则失败。该执行方式需要专用游戏镜像，普通宿主 process 不承诺 UID 隔离。

交付完成后允许记录停止状态的本人源码与日志；此留证钩子不改变候选，后续仍执行 Scope 导入、Filter 与 Gate。Agent 放置的证据符号链接不能由监督端跟随读取。

## 回放

manifest 是发布完成标记，记录快照、游戏、任务、种子、split/purpose、大小与 SHA256。页面只读已提交回放；当前正式 selected_version 优先，兼容旧归档身份字段。独立 showcase 优先于评分对局，不进入成绩卡。API 拒绝版本改变、越界、符号链接及摘要不符的回放。

容器摘要同步只传输当前保留版本的完整回放；支持串行晋升和群体/树提交。前端只从回放 HTML 提取 JSON，执行代码来自插件自带播放器，在 allow-scripts 的独立 iframe 中通过 MessageChannel 交接。切换实验或离开游戏页使旧请求失效并关闭端口。

## 兼容与范围

新接口用于新运行；已冻结的游戏和评分身份不改写。正式版 LiteAgent 命名、轮间热修复、图表缩放、用量和刷新频率继续保留。不迁入开发版的每席不同算法子运行编排或 CANN 变化。狼人杀真实三后端调用及四种游戏专用镜像尚需对应环境验收，不以离线替身证明实网可用。
