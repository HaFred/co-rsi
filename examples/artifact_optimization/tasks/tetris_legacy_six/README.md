# 原六方向俄罗斯方块指令复刻

来源是保留的 `tetris-arena-20261123-1205-training-first-5r`，方向定义及指令来自
`codex/wip-before-develop-20261123` 的原场景代码，角色名与真实实验报告的 lineup
一致。原每一轮原生会话的完整 TASK.md 没有在该宿主归档中找到；本包保留可追溯
的指令生成模板，不把重新整理的文本声称为每一轮原始消息。

| Agent | 原方向 | 新方向文件 |
| --- | --- | --- |
| expectimax | 按未来方块概率做 chance-node 前瞻 | context/objectives/expectimax.md |
| monte-carlo | 有界 rollout，共用未来方块与垃圾样本 | context/objectives/monte-carlo.md |
| tactics | 按落子模式切换的战术状态机 | context/objectives/tactics.md |
| adaptive | 按可观测信息和来袭垃圾自适应 | context/objectives/adaptive.md |
| distillation | 搜索教师蒸馏为紧凑策略 | context/objectives/distillation.md |
| self-play | 根据本地对局与历史进行策略学习 | context/objectives/self-play.md |

`context/task.json` 设置 `num_agents: 6`，每个方向用 objective_file 指向独立 Markdown。
`operators.yaml` 是新版通用算子绑定片段，模型沿用 DeepSeek-V4.1-Flash-1017，单角色
超时 1800 秒；它不是完整可运行 Recipe。将这些绑定合入任务 Recipe，并让 Target
包含 agents/** 和 context/**，只允许编辑 agents/**，context/** 必须只读。

`agents/<role>/policy.mjs` 来自原第一轮前的父策略，最终接受策略保存在只读参考目录。
`context/reference/provenance.json` 记录原代码提交、历史源文件及策略的 SHA-256 和五轮原始随机种子。
维护任务源码时，在 `runtime_patches` 说明影响使用或复现的改动，原始摘要继续作为来源记录。
每次运行根据实际使用的策略字节计算版本身份，训练证据也根据导出策略的实际摘要与探测报告匹配。
训练工具和游戏源码在运行中作为只读任务资源提供。维护时保留文件的版权和许可声明。
[仓库许可证](../../../../LICENSE)

蒸馏和自博弈保留“先训练、再探测导出、然后自由优化”的顺序要求。恢复的脚本
保留原命令参数，方向文件仅将旧 `/arena-out`、`/state` 等路径改为新工作区与临时
目录。未恢复旧模型密钥，不启动模型、训练或比赛。

通用群体编排现支持冻结阵容、并行持久会话、同种子轮转座位、逐角色独立晋升和断点恢复。
完整入口为 `examples/tetris_group/recipe.yaml`，已接入任务侧 Target/Benchmark；插件注册文件为
`examples/tetris_group/rsi-lab-artifact.yaml`，启动时绑定任务输入指纹。学习证据通过任务审计核对。
当前原生驱动仅接受正常完成且验证通过的交付，尚未启用旧版超时草稿收集。
新版六角色一轮实验已完成真实模型优化、训练与正式对局；该结果用于验证新流程，不等同于复现旧五轮结果。
