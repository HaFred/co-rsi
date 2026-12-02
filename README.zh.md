# CO-RSI

[中文](README.zh.md) | [English](README.md)

CO-RSI 是面向 AI 系统的递归自演进框架，旨在让交付产物、智能体 Harness 和模型协同演进，并在统一的评测标准和成本约束下比较不同演进算法的效果。

## 核心特性

- 在相同任务上比较提示词、工具、运行配置等 Harness 资源，或比较论文与算子工程等产物的不同版本。
- 用 Recipe 组合评测器、演进步骤与准入策略，明确候选可以修改哪些资源。
- 按运行归档候选快照、评分和模型用量，中断后可恢复受管步骤。

## 安装

推荐从源码安装，CLI 和 WorkSwarm 共用这份 CO-RSI 项目。

准备 Git、uv、Python 3.11–3.13 和运行中的 Docker。在 Windows 上使用 PowerShell。

```sh
git clone --branch develop https://gitcode.com/openJiuwen/co-rsi.git co-rsi
cd co-rsi
uv sync --locked
```

环境检查与配置预览见[安装指南](docs/zh/how-to/install.md)。

## 快速上手

使用已有 SearchQA 配方启动 LiteAgent 演进。选择 CLI 或 WorkSwarm，完成模型配置并启动实验后，即可跟踪运行进度。

| 操作方式 | 入口 |
| --- | --- |
| 在终端运行 | [CLI 上手](#cli-上手) |
| 在页面操作 | [WorkSwarm 上手](#workswarm-上手) |

### CLI 上手

**1. 配置模型。** 在仓库根目录创建 `.env`，填写容器可访问的模型服务地址和模型名。答题与修改可以使用同一个模型。

```dotenv
OPENAI_BASE_URL=<model-service-url>
OPENAI_API_KEY=<api-key>
MODEL_NAME=<target-model>
WORKER_MODEL_NAME=<worker-model>
```

**2. 启动演进。** 从仓库根目录执行：

```sh
uv run corsi run --config builtin:searchqa/searchqa.yaml --output ./runs/searchqa-evolution --audit-final
```

**3. 跟踪进度。** 在终端查看准备、演进阶段和评测进度。运行结束后，打开 `runs/searchqa-evolution/README.md`，查看最终 Test 评分、选中版本和尝试结论；沿报告链接打开 `changes.md` 查看实际修改。

### WorkSwarm 上手

**1. 安装插件并连接项目。** [下载安装 WorkSwarm](https://www.openjiuwen.com/workswarm)，然后从 CO-RSI 仓库根目录执行：

```sh
uv run python plugins/rsi-lab/deploy.py
```

启动或重启 WorkSwarm，打开侧栏的 **CO-RSI**，填写本仓库根目录的绝对路径并点击「连接」。命名实例的安装位置见[插件安装说明](plugins/rsi-lab/README.md#安装和连接)。首次运行前，按[运行环境说明](docs/zh/how-to/run-in-workswarm.md#打开-co-rsi-并确认连接)准备镜像。

**2. 选择模板。** 在「新建实验」选择 **searchqa → Harness → LiteAgent**，任务模板选择 `examples/searchqa_harness/searchqa.yaml`，方法模板选择「沿用任务模板 / 手动配置」。核对表单中的 Train/Validation/Test 题量和「最大尝试」后再运行；如需与 CLI 示例使用相同题量，填写 `32/16/32`。

**3. 启动运行。** 在「API 与模型」填写并保存模型连接设置，将实验名设为 `searchqa-evolution`，并将「最大尝试」设为正整数（`0` 表示只评测初始版本）。勾选「确认调用真实模型」，点击「生成并运行」。

**4. 跟踪进度。** 在「实验记录」打开本次运行，查看状态、阶段和调用进度。运行结束后查看 **TEST**、选中版本和「尝试」。

## 运行结束后查看结果

CLI 从运行目录的 `README.md` 读取报告；WorkSwarm 从「实验记录」打开详情。先看最终 Test 评分，再查看选中版本和尝试结论，最后打开 `changes.md` 核对实际修改。

下面是一条结果记录的阅读示意：

| 报告内容 | 示例 | 含义 |
| --- | --- | --- |
| 尝试 1 | 修改 `prompts/system.md`，候选被采用 | 本次修改通过了准入判断 |
| 选中版本 | 尝试 1 的候选 | 最终 Test 评测这个版本 |
| 最终 Test | 完成 32/32 题，Hard 50% | 32 题均完成评分，其中 16 题严格匹配 |
| 实际修改 | `changes.md` 中的文件差异 | 查看候选具体改了什么 |

若尝试结论为拒绝，沿「选中版本」确认本次最终采用的版本，再读取它的 Test 成绩。

![演进详情中的选中版本和 Test](docs/zh/images/workswarm/workswarm-result.png)

[完整 WorkSwarm 操作指南](docs/zh/how-to/run-in-workswarm.md)介绍进度跟踪、结果比较与恢复。

## 下一步

- [开发 CO-RSI](docs/zh/how-to/develop-corsi.md)：新增算法、Benchmark 和 Harness。

- [完整 SearchQA 实验](examples/searchqa_harness/README.md)：运行基线并比较演进结果。
- [使用自己的问答数据](docs/zh/tutorial/01-first-evolution.md#使用自己的问答数据)。
- [其他案例](examples/README.md)与[全部文档](docs/README.zh.md)。

## 框架架构

![演进框架总体架构](docs/zh/images/architecture/architecture-overview.svg)

[了解框架架构](docs/zh/explanation/architecture.md)

## 相关链接

- [openJiuwen 官网](https://www.openjiuwen.com/)
- [WorkSwarm 官网与下载](https://www.openjiuwen.com/workswarm)
- [openJiuwen GitHub 开源仓库](https://github.com/openJiuwen-ai)
- [openJiuwen AtomGit 开源仓库](https://gitcode.com/openJiuwen)
- [CO-RSI 开源代码仓](https://gitcode.com/openJiuwen/co-rsi)

## 许可证

CO-RSI 自有代码采用 [Apache License 2.0](LICENSE)。随仓分发的第三方材料及其许可见[第三方声明](Third_Party_Open_Source_Software_Notice.txt)。

本产品仅作为流程编排工具，不包含 AI 模型能力；用户在连接AI模型用于特定业务场景时，需自行承担欧盟 AI 法案等相关合规义务
