# 统一游戏任务

坦克、俄罗斯方块和狼人杀共用 `Game` / `GameTarget` / `GameBenchmark`。`Game` 定义描述、准备执行、终局检查和私有练习；`GameTarget` 负责快照物化、受管执行和产物发布；`GameBenchmark` 准备固定任务并承接游戏自己的评分。物理、观察、动作和评分留在游戏实现，不加入通用算子。

## 策略与私有测试

任务必须提供 `context/game.json`，声明 `corsi-game/1`、玩家、策略路径、观察和动作空间。JS 策略实现 `act(observation, actionSpace)`，返回 `{action: gameAction}`。狼人杀执行原生 Harness，保留三种后端和文本决策接口，不要求改写为 JS。

Agent 从工作区内的 `context/GAME_API.md`、规则和目标说明开始；厨房还提供 `context/ACTION_GUIDE.md`。使用 `python context/probe.py --describe` 查看接口，使用 `--output <新目录> --seed 17` 自测。狼人杀的原生练习入口见其任务说明。每轮使用新的隔离 Worker，只能读自己的策略、公共资料和本人只读历史。私有服务返回本人观察、动作、成绩与生命周期，不返回对手代码或全知回放；结束后回收受管进程和工作区。

## 固定数据集

`evaluation.benchmark.config.seed_sets` 可分别配置 `train`、`val`、`test` 的种子列表；数量由列表长度决定。各列表非空、无重复、互不重叠，Valid/Test 在 prepare 时冻结。示例：

```yaml
evaluation:
  benchmark:
    module: examples.tank_arena.task_adapter
    name: Benchmark
    config:
      seed_sets:
        train: [17]
        val: [101, 211, 307]
        test: [1009]
```

| 默认群体配方 | Valid 世界 / 对局 | Test 世界 / 对局 |
| --- | --- | --- |
| 坦克，4 席轮换 | 3 / 12 | 3 / 12 |
| 俄罗斯方块，6 席轮换 | 3 / 18 | 3 / 18 |
| 厨房，4 席轮换 | 3 / 12 | 1 / 4 |
| 狼人杀，1 cohort、6 席轮换 | 1 / 6 | 1 / 6 |

坦克、俄罗斯方块和厨房 Valid 默认为 101/211/307；前两者 Test 为 1009/2017/3011，厨房 Test 为 1009。狼人杀默认配方 Valid 为 101、Test 为 1009，可配置 cohort 规模。厨房另提供单策略四席对照配方。

公开固定自测种子 17 属于开发数据，反复调参后不能作为留出成绩。私有服务另提供逐轮变化的建议训练种子 `17001 + round_index`，拒绝实际正式 Valid/Test 种子。世界种子只取任务中的 seed，不叠加群体座位计划种子；`evaluation_seed: 17` 固定跨轮座位计划。

通用 group 在同一轮冻结队友，每个候选只替换自己的策略并相较自己的父本晋升；同轮接纳多个候选后，合并阵容成绩未必单调上升。Train 用于训练表现，Valid 用于晋升，通用 Recipe/Experiment 入口完成后对最终选中版本自动运行 Test。Test 不参与选择。

## 展示与用量

展示使用独立随机种子，持久化后复用，标记 `purpose=showcase`，不作为 Train/Valid/Test 成绩。打开页面不会发起新对局；原生模型展示也必须受管并计量。产物 manifest 最后提交，记录快照、游戏、种子、split/purpose、完整状态及文件摘要；读取时核对身份和摘要。必须显示选中快照对应的成绩和回放。

RSI Lab 使用可信游戏播放器和沙箱 iframe。团队卡片只显示 team；竞技任务保留自身指标。群体折线图按 Agent 展示 Valid 晋升曲线，Train/Test 通过指标卡展示。尚未完成 Test 时明确显示未完成，不补造数据。

Token 汇总合并框架与原生优化记录并去重。纯本地对局声明零模型调用；狼人杀保留实际逐轮 usage。未知用量不能显示成零，部分用量显示已知数量并标记不完整。

## 必要验证

| 改动范围 | 定向入口 |
| --- | --- |
| 描述、数据集、私有练习、选中回放 | `tests/integration/test_game_interface.py` |
| 用量解析 | `tests/adapters/targets/games/test_usage.py` |
| 最终 Test 收尾 | `tests/run/test_game_finish.py` |
| 四种游戏模板与展示汇总 | `tests/plugins/rsi_lab/test_game_catalog.py` |
| 插件交互 | `node --test tests/plugins/rsi_lab/rsi_lab_frontend.cjs` |
| 游戏规则改变 | 对应游戏的规则测试 |

按实际变更选择入口，不为文档整理跑付费模型或完整演进。共享契约集中测试；游戏测试验证物理和评分，不重复模板字段。恢复覆盖关键提交边界，避免把参数笛卡尔积扩成大量相同场景。权限隔离、进程回收、超时和产物身份检查保留。已有运行沿用冻结实现，本指南用于新运行。

合作厨房及其公开规则、地图与引擎由 Issue #25 的后续接入 PR 交付；本批先建立共享接口及三类游戏。文中厨房的数据规模是后续配方的约定，当前官方目录尚不提供厨房模板。
