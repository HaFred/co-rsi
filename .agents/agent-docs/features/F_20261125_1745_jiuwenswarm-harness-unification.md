---
id: F_20261125_1745_jiuwenswarm-harness-unification
title: JiuwenSwarm 统一 Harness 接入实施与验证
type: F
author: longyongliu
author_email: longyongliu@huawei.com
modules:
- src/corsi/agents
- src/corsi/adapters/workers
- src/corsi/adapters/targets/harness
- src/corsi/run
- src/corsi/substrate/sandbox
files:
- src/corsi/agents/jiuwenswarm/runtime/run_agent.py
- src/corsi/agents/registry.py
- src/corsi/agents/jiuwenswarm/source/build.py
- src/corsi/adapters/targets/harness/jiuwenswarm.py
- src/corsi/adapters/workers/jiuwenswarm/broker.py
- src/corsi/adapters/shared/native_options.py
- src/corsi/run/harness.py
- tests/run/test_jiuwenswarm_worker_execution.py
- tests/integration/sandbox/test_jiuwenswarm_unified_harness.py
designs:
- D-20261125-1040-official-harness-integration
---

# JiuwenSwarm 统一 Harness 接入实施与验证

## 交付范围

固定 Target 与 Worker 共享可信容器身份，process Worker 可显式选择。`jiuwenswarm-source` 把选中快照的项目源码发布为只读制品。历史真实容器编辑与源码 A/B/A 结果为 2 通过、98.43 秒，使用本地模型替身，报告 `harness-jiuwen-finish.xml`。

公共派发和后续验证范围见[公共实施](F_20261130_1232_harness-runtime-liteagent.md)。

当前准备入口仍通过 `run/experiment.py` 冻结 JiuwenSwarm 文本 `prompt_profile_identity`，历史缺失曾被独立 prepared 验收拒绝。修复及脱敏收据归入下文的历史故障。输出信封硬限和首片段超时各自保留故障记录。

### 初次接入范围

当时的统一接入方案已并入 [JiuwenSwarm 统一接入设计历史](../designs/active/D-20261125-1040-official-harness-integration/design.md#5-设计评审记录)（原 `D-20261125-1721-jiuwenswarm-harness-unification`），用户于 2026-11-25 确认按设计实施。基线为 e43b35d9 加用户原有未提交 Diagnose、doctor 和研究设计修改。本记录仅归档统一接入任务，不把这些既有改动计为本特性产出。实际契约维护在 S_15_agent-components 与 S_11_recipe-assembly。

这是对官方四 Harness 接入的补充，不替代已有 JiuwenSwarm profile、连续会话或算法设计。原有源码演进可行性研究文档保持独立。

### 初次接入的开发与验收状态

| 单元 | 当前状态 | 依据与剩余工作 |
| --- | --- | --- |
| I-01 能力、配置与身份 | 实现及验证完成 | 五后端选择、历史 process 兼容、身份冻结及公开配置回归通过。 |
| I-02 Broker Worker | 实现及验证完成 | 原生读取/创建/修改、候选配置隔离、取消无回写、计量与清理通过。 |
| I-03 源码 Target | 实现及验证完成 | POSIX 并发、发布中断恢复、损坏拒绝、真实入口 A/B/A 和基线保护通过。 |
| I-04 资源与交付 | 实现及验证完成，待用户确认交付 | Hello World、wheel 资源、仓外 CLI 评分/恢复、公开说明与契约已同步。 |

本表是本特性的唯一开发进展位置。设计保留目标与确认记录，不写入本轮测试结果。完成口径沿用设计 V-01 至 V-09，不以 Windows 离线通过代替 Linux 原生验收。

## 实现与依据

旧 NativeAgentClient 在执行时查询 Harness 注册表，直接更换注册项会改变历史 Recipe 的 Worker。现保留 JiuwenSwarmWorker，并在 create_worker 中以缺省/显式 process 选择旧类，显式 broker 才选 JiuwenSwarmBrokerWorker。新 Experiment 使用 agent.worker.execution，装配为内部 worker_execution；公开 Experiment 不接受内部字段。流式网关分支按实际冻结执行方式判断，不能仅看 Harness 是否具备 Broker 能力。

Broker Worker 在控制端无需本地 JiuwenSwarm 环境；其 Task 镜像持有固定依赖。Task 使用可信 Worker 模板，将候选 agent.yaml、Skill 等只当工作区数据。原生文件工具支持读取、创建和修改，未开放删除，回执列出支持操作；Scope 继续检查真实差异。原 process Worker 默认仍禁止创建和删除。现有研究配置显式选择 process，AHE 的 MiniAgent editor 保持原选择。

固定内核身份由来源清单、依赖锁、平台、受信 runtime/Task/Worker 代码摘要派生，新容器配置在准备时冻结，Task 调用模型前比对。历史没有新 runtime_identity 的固定 Target 不强行补发空字段，以保持旧 Task 请求形态。Broker 新增 Jiuwen Worker 与源码产物能力声明。

jiuwenswarm-source 只提供 Target。显式 setup 复用固定后端准备，将跟踪源码复制为仓外私有基线，候选仅开放 Process CLI 的 machine_entry.py。该文件在锁定 Swarm 提交中存在，runtime/entry.py 明确导入；真实任务 A/B/A 已证明该文件进入原生模型请求路径。Core/依赖保留在固定 Task 环境，不通过邻居路径推断候选 Core。

源码环境将完整基线文件清单单独保存，只把清单摘要和小型环境身份写入 Recipe，避免大仓文件映射突破单文件配置大小限制。产物按有效源码和环境定位；每 key 使用 POSIX flock，先发布不可变 tar.gz 和独立 artifact-identities，再发布 Broker 回执。恢复可核验孤立产物并补回回执；已发布产物丢失或损坏不得静默重建。Task 只读挂载、核对摘要并解包到私有目录，Swarm 显式覆盖固定安装，Core 保持锁定，检查启动及延迟导入来源。

未选择直接修改共享安装目录，也未将 Node 构建器用于 Python。共享 SourceArtifactTarget 沿用原 NodeSourceTarget 导入别名；源码准备及打包时间计入任务时限，取消后等待打包线程停止再返回。没有声称修改源码会提高基准成绩。

## 验证结果

正式验证使用 Docker Linux x86_64、Python 3.12.12，原生 Task 镜像为 `corsi-jiuwenswarm-unification:20261125-final`；准确镜像标识以证据 environment.json 为准。控制端根目录另已按锁文件建立 Python 3.12 开发环境。早期 Windows Python 3.14 结果仅用于排障，不作为原生验收。测试使用本地 HTTP 模型替身与真实 JiuwenSwarm SDK、Broker、容器及受管归档，没有调用付费模型。

证据根目录：`.cache/validation/jiuwen-linux-evidence/`（本地未提交）。

| 范围 | 实际结果 | 证据 |
| --- | --- | --- |
| Worker、配置、源码、身份与恢复单元组 | 192 passed，15 subtests passed | unit-final.xml |
| 发布窗口故障补验及源码完整组 | 12 passed；产物提交后身份发布中断、孤立产物接续、已登记损坏拒绝 | source-publication-final.xml |
| 新增原生统一接入 | 6 passed | native-unified-final.xml |
| 五后端及连续会话兼容组 | 213 passed，2 skipped | compatibility-final.xml；两项 skip 为未配置 Rust builder 的原有 Codex 原生构建夹具 |
| 原有 Jiuwen 原生行为 | 首轮 19 passed，2 failed；修正两处过期测试入口后，两项重跑均通过 | 原始报告与 native-legacy-recheck.xml 分别保存，不宣称单次全组 21 green |
| 仓外 wheel 正式运行与恢复 | 2 passed | installed-wheel.xml；最终 wheel 另由新增原生 CLI 两例验证 |
| 公开源码环境准备与检查 | 7080 个跟踪文件，ready=true，issues=[]，model_calls=0 | source-setup-final.json、source-environment-final.json |

新增原生六例证明：可信 Worker 模板读取/创建/修改并保护只读文件；模型请求挂起时取消且无回写；公开 NativeAgentClient 无宿主后端路径运行并完成计量；真实 machine_entry.py 的 A/B/A 标记仅在 B 的模型请求出现且基线不变；已安装包的固定 Target 与源码 Target 均通过公开 Experiment CLI 得到 score=1，恢复复用归档且不增加模型调用，报告 Test=1、failure=0。独立副作用和清理摘要保存在 native-details/ 的 worker-edit、worker-cancel、worker-client、source-loading、fixed-target、source-target JSON。

POSIX 测试还覆盖可执行权限、中文跟踪文件、同 key 锁、取消等待和打包线程收尾、完整产物身份以及损坏失败。完整基线清单单独保存且摘要校验，未嵌入 Recipe。构建交付为 dist 中的 sdist 和 wheel；未运行格式化或静态检查工具。

## 检视、交付与限制

按 corsi-review 对本特性差异进行有边界的只读自检，核对注册/工厂/调用链、历史 Recipe、可信 Worker 模板、产物发布/恢复及安装资源。发现的原生旧测试 extends 配置及退休导入已修正并重验；重复 YAML 键由严格 builtin 加载回归覆盖。没有独立审阅者，不虚构外部评审或用户验收。设计保留 active，交付确认后再归档。

源码演进仅开放 Process CLI 的 machine_entry.py，Core 与依赖固定；不是完整 Core 源码演进。原生文件工具提供 read/create/modify，不提供 delete，回执明确声明。模型替身验证接入与恢复契约，不证明真实模型能力或演进收益。未配置 Rust builder 的两项原有 Codex 原生构建测试未执行，其他相关共享源码兼容测试已运行。

用户原有 Diagnose、doctor、证据预算与研究设计改动保留，未作为本特性产出覆盖。未提交代码，未创建 PR。若后续要求提交，先确认三项组织计划：feat(harness) 实现与活动配置，test(harness) 回归，docs(harness) 契约与实施记录。

### JiuwenSwarm 文本提示策略、基础配置与最终输入核验

原记录 `F_20261117_2150_jiuwenswarm-text-profile`，作者 longyongliu。

#### 验证证据与边界

源只读挂载、network none的固定Linux验证镜像证据：base/composition/runtime98通过；guard/Gateway22通过；profile与兼容50通过及19 subtests；原生profile10通过；额外SDK拒绝3项为子集补验，不能累计为13个独立场景；最终wiring/profile/base37通过。XML和命令分别在`.cache/validation/`、`local_runs/20261117-qa-profile-validation/`、`local_runs/20261117-prompt-guard-unit/`。

本地独立批次`local_runs/20261117-qa-text-aligned/`已冻结643文件，快照manifest SHA为8ce571440d6796683f35e5f2487f12ce61b385d2e14f0da805fdfe6c93b01ca6。新framework/Task/validation镜像均从当前wheel离线构建；已装src203+library107逐文件匹配且来源为site-packages。旧镜像保留。快照中的README在本次使用说明补写之前，生产文件无后续改动；文档不混称冻结产物。

安装后扩大单元首跑298通过、19 subtests、9处旧预期失败；已确认是本轮新预算契约导致的旧断言，原失败XML保留。测试预期修订作为独立测试revision，仅挂载tests重验，不覆盖生产快照/镜像。安装后原生正负向、完整六Benchmark本地provider链路、最终摘要交叉核验及真实冒烟尚未全部完成，不能把源测试收据当作最终安装产物通过。

旧2129安装后Native10已通过；两处fixture修订后307 tests及19 subtests通过。随后独立prepared验收实际阻断：Experiment的`_validate_config`调用normalizer却丢弃返回，导致配置只在执行时生成identity，raw Recipe未冻结。此前仅凭normalizer与Target边界测试推断公共Experiment冻结完整，覆盖不足；旧候选标记rejected_missing_frozen_profile_identity、付费名单为空、真实调用0。未把问题绕过为验收放宽。

修复只在C Experiment验证阶段将Jiuwen qa Target的normalized identity复制回agent.target，发生在composition/config SHA之前；不将所有normalizer默认值写回，不影响其它Harness或Worker形态。新增六Benchmark的公开V2 load/plan/Recipe一致与已保存配置代码漂移拒绝回归。源wiring+配置共109通过/55.46秒。后续重新冻结r2、新wheel/tag/目录和prepared输入，旧版本全部保留；只有相同文件SHA/固定后端的负向Native覆盖可明确继承，不能写成新镜像重跑。

r2实际完成全部离线门槛：manifest dd5f62012f57b44227e62d2560778f791caa3be7a4f095d365b0a731d78ffe5c，Task image83049eae6fd00241f097c68ebbe99f5ec26aef89321cdb9919b9caa5f952f044。三镜像src203/library107字节与安装来源一致；313 tests+19subtests通过，输出/NativeClient9通过；8doctor/prepare及独立formal180/smoke2准备身份一致，Broker真实MODEL_NAME白名单为deepseek-flash。

新镜像六Benchmark真实Broker/原生Task/原grader接本地provider各1题全部通过，436.85秒：每项1本地请求、恢复0新增、Task/Gateway/Tasknet 404，SDK/Gateway/HTTP三方消息和system摘要一致，独立公开题面SHA/逐字内容一致、raw Recipe identity相同。system均2212字符，四个Safety等section保留。仅controller/provider测试上行route切到独立internal网络，结束后该网络及controller按name/ID/owner核删除；不挂根.env、不挂src/library，外网/付费0。固定回复42只证明流程，不能当模型成绩。四生产文件SHA、六来源pin及268包指纹一致的Native10负向按明确scope继承，记录new-image-tests-run=0，非新镜像重跑。

#### 新运行与遗留

离线及独立检视门槛通过后，先AIME/Hotpot各1 Sealed冒烟，之后六项正式AIME20、其余各32共180；零Worker/Train/Gate/候选、repetition1、retry0。同当前MODEL_NAME，新Compose项目、新固定镜像和输出，费用未知不宣称费用上限。保持原评分分母和真实账单；模型length失败计零，设施/用量未知/清理异常先停止后续派发。

全部离线及检视通过后已仅放行两个真实冒烟，授权/门槛SHA见r2 evidence/root-release.json；正式六项须待两冒烟闭合后放行，结果续写本F及本地C记录。旧成绩不被替换。新条件同时改变预算与提示策略，前后差异不足以识别单一因素因果。付费演进、冻结迁移和更大实验不在本次新运行范围内。未自动提交或推送，未运行格式或静态检查。

#### r2 最终真实基线闭环（180 + 2）

2026-11-17 23:46 Asia/Singapore：正式180题已全部终态且严格验收通过：178题正常判分、仅AIME 2题因模型finish_reason=length按既定失败分0计入完整分母。正式180次真实HTTP，输入319,279+输出150,522=469,801 Token；两独立真实冒烟另计2次HTTP/4,888 Token，不并入正式成绩。global共182个执行范围、182次HTTP/474,689 Token。模型用量完整，价格缺失，费用未知。

| Benchmark | 正常判分/计划 | 主指标 | F1 | 长度失败计零 | 真实Token |
| --- | ---: | ---: | ---: | ---: | ---: |
| aime | 18/20 | 0.900000 | — | 2 | 130,010 |
| searchqa | 32/32 | 0.656250 | 0.822925 | 0 | 60,741 |
| hotpotqa | 32/32 | 0.625000 | 0.750685 | 0 | 75,391 |
| nq | 32/32 | 0.500000 | 0.784426 | 0 | 28,914 |
| triviaqa | 32/32 | 0.687500 | 0.796131 | 0 | 55,928 |
| musique | 32/32 | 0.625000 | 0.753125 | 0 | 118,817 |

全部case均经原grader独立复算、冻结公开题面SHA、SDK与Gateway最终messages/system SHA、完整物理用量与账本一致性、固定失败分/分母、逐项资源404及resume零新增调用核验。Worker/Train/Gate/候选/重试均为0；未基于Sealed成绩修改任何预算、提示或评分条件。global 182的Task/Gateway/任务网络546项资源全部404；本批Broker和Compose网已按project/name/ID独立移除，仅本批state/auth卷保留，未触及其它项目。

结果与完整小数见`CO-RSI/v1_mvp/local_runs/20261117-qa-text-aligned-r2/RESULTS.md`及`summary.json`；计量/恢复/清理的独立收据见`evidence/*-acceptance-after-resume.json`、`*-broker-after-resume.json`、`formal-broker-final.json`、`broker-down.json`与`validation/final-independent-review.json`。离线local-provider固定42回复、旧中断运行及两smoke均未混入正式成绩。

与旧Jiuwen的数据/评分逐字节相同；历史Mini五QA数据亦相同，但历史Mini没有AIME基线，且历史Hotpot/Mu为16k/300/420，当前两base已对齐32k/600/720。profile、轮数/请求上限和部分预算同时改变，不能把成绩差异全部归因单一因素，也不能把旧Mini Hotpot含未知用量的已知Token当作完整成本。

### Jiuwen原生资源YAML范围适配及离线验收

原记录 `F_20261118_1336_jiuwenswarm-prompt-skill`，作者 longyongliu。

#### 验证版本与证据

相对Git基线4e2ab72082ffe235514a451629c35b469c259e63的未提交C侧候选。离线快照、wheel及三角色镜像在`local_runs/20261118-jiuwen-skill-03/`冻结；安装源码逐文件哈希与快照一致，沿用原独立环境六项来源锁定及268个包，pyproject/uv.lock未改。正式验收没有挂载src/library，不加载根.env，不访问外部模型。03镜像之后仅新增测试/文档，最终内容比对收据限制证据适用范围。

| 范围 | 实际结果 | 证据 |
| --- | --- | --- |
| 三角色安装/环境身份 | 全部通过 | skill-03/evidence/installed-*.json |
| 原生SDK纯文本与Skill正负例 | 14 passed | skill-03/evidence/native-profiles.xml |
| 正式Broker/Task合法读取、拒绝私有文件 | 2 passed；2/1次本地请求、计量完整、零挂载及资源404 | skill-03/evidence/formal-task.xml |
| 扩展C侧单元回归 | 299项通过、8项跳过；首次298通过/1环境失败，补挂只读config后该项通过 | skill-03/evidence/installed-unit-corrected.xml、broker-config-corrected.xml |
| component双资源选优/恢复/冻结迁移及AHE编辑 | 2 passed；均实际修改并选中双文件候选，component另验NQ基线/双文件迁移，resume零新增 | skill-03/evidence/task-lifecycle.xml |

最终`evidence/final-review.json`确认当前生产文件与03冻结候选一致，正式链路10个Task的30项隔离资源均不存在。8个跳过项依赖外部FLASHRSI_SOURCE参考仓库，不是Jiuwen测试跳过。扩展回归有4个未知unit marker警告，来自测试镜像未挂pytest项目标记配置；未运行格式化或静态检查。首次补充回归误选不存在的test_experiment.py导致未收集测试，该收据也保留，不计为通过。

正式Task原生读取正/负例计量完整。完整演进场景使用既有SyntheticBenchmark，其自定义评分不在确定性评分器计量白名单内，报告保留unmetered/unknown警告；不能声称模拟演进汇总用量完全已知。实际Target execute调用单独核对完整，两文件迁移由verify_experiment_pair独立通过。该测试约束不修改生产评分白名单或计量内核。

失败候选01/02及诊断探针保留在各批evidence。测试诊断探针不是通过证据。完整复现命令与原始失败说明续写`local_runs/C_开发与验证记录.md`。

#### 限制与交付边界

本地模型按公开标记产生可控改动和答案，只证明资源实际消费、Train边界、选优、恢复、迁移及清理，不证明真实模型效果。尚未执行双资源真实基线、指令消融、联合演进或AHE付费实验。六Benchmark的旧text结果不自动成为新Skill基线。未修改A/B、依赖锁、根.env或其他窗口容器；未提交、推送。本轮完成后仍需用户另行批准真实多资源预算。

#### 最终候选、证据效力与交付

本地检视发现通用资源filter还会覆盖GEPA/ACE/OPRO原有准入/playbook规则；已限定这些单指令方法保留原filter，component/AHE才使用JiuwenResourceGuard。六Benchmark×三方法的现有用例增加对应filter断言，未修改任何算法内核。最终resource-04三角色安装核对通过，当前生产字节与冻结候选一致。

| 范围 | 实际结果 | 适用候选/收据 |
| --- | --- | --- |
| 最终配置/权限/方法回归 | 337 passed、8个外部参考测试跳过 | resource-04/evidence/installed-unit.xml |
| 共享编辑器及MiniAgent默认回归 | 50 passed；相关生产文件与04相同 | resource-03/evidence/shared-editors.xml |
| 原生SDK与正式Task正负例 | 15+2 passed；Target、传输、资源代码及依赖与04相同 | resource-02/evidence/native-profiles.xml、formal-task.xml |
| 三资源component/AHE实际修改、选优、恢复；component三资源冻结迁移 | 2 passed，900.17秒；两方法选中相同非初始三文件快照 | resource-03/evidence/task-lifecycle.xml |
| 六Benchmark实际缓存、公开上下文、独立评分、Test-only、恢复 | 6 passed，559.61秒；本地模拟模型，不代表真实效果 | resource-03/evidence/six-baselines.xml |
| 最终编译适用性 | 10份真实已验收实验的Scope/算子配置逐项完全一致，0模型调用 | resource-04/evidence/compiler-equivalence.json |

resource-04相比03仅有单指令方法filter保留条件及对应测试断言；将03编译器与04安装编译器用于十份实际已完成的component/AHE/基线/迁移冻结输入，独立比较Scope和算子配置一致，因此沿用相应真实链路证据。02到04的Target/原生资源与传输模块未变，独立环境身份一致；差异清单与安装证明由resource-04/evidence/final-review.json固定，不能无条件沿用到后续候选。

最终适用证据合计412 passed、8 skipped。独立汇总确认16个Task关联48项隔离资源不存在，provider internal网络已移除，恢复零新增；component迁移实际复制prompt/skill/config三份选中字节且目标零Worker。自定义SyntheticBenchmark保留component5/AHE3条unmetered评分警告；正式Target执行用量完整，六真实数据评分测试用量完整，价格/真实模型收益不作推断。observation sink unavailable仍是既存过程观测限制，未改A/B内核掩盖。

已按corsi-review复核本轮差异、配置入口、资源消费、补丁双schema、算法filter、权限、迁移及证据适用范围，未发现本范围未解决的阻断项。日常说明在README，详细命令/失败留存在C记录第96节。未运行格式化/静态检查，未改保护文件、依赖锁或根.env，未启动付费实验、提交或推送；设计继续active，真实模型效果与用户验收另行记录。

#### 后续已授权真实配对实验（2026-11-18）

以上未启动付费实验为离线交付时状态。随后用户明确批准本组400000 Token软额度、现有模型引用、Target16384/Worker32768、SearchQA三组4/2/4及两组各1候选、NQ baseline/transfer各Test4零Worker。批次local_runs/20261118-jiuwen-paired-real-01使用resource-04镜像，生产代码及锁定环境未改。

五阶段完整。SearchQA baseline/prompt-only/joint最终Hard/F1均1/1；prompt-only修改system.md，joint修改system.md和Skill、未改agent.yaml。两候选均未严格改善Validation，原Gate拒绝并选中初始资源。NQ baseline EM0/F1=0.5375，冻结迁移EM0/F1=0.6075；迁移的是初始资源，不能声称收益。累计327148 Token、83模型请求（79 Target+4 Worker），费用未知。

三组配对、40条Target评分离线重算、各阶段resume零新增、Broker独立账本及Task资源404通过；项目Broker/网络退出，身份卷保留。40次Target执行有39次原生Skill读取。首轮离线配对的只读缓存挂载错误修正后重验通过；自动审批超时重试通过，无剩余阻断，没有新增模型调用。详细命令/失败/结果见C记录第97节及本批RESULTS.md/evidence。真实接入闭环已有证据，收益和统计效果尚未建立；未提交或推送。

#### 扩展对照及提交前检视（2026-11-19）

用户随后批准SearchQA三组32/16/32、seed42、演进batch8、各4次尝试及累计300万Token软额度。本组baseline、prompt-only、joint的Test Hard分别25/32、24/32、27/32，F1分别0.8568452381、0.8675595238、0.8895833333。联合组attempt-1晋升，实际修改system.md及strict_output/SKILL.md，agent.yaml未变；prompt-only仍选中初始快照。8次尝试中3次diagnose结构化输出失败，5个候选进入Gate；不能称为8个有效候选或稳定收益。累计2210215 Token、645模型请求，恢复零新增、资源清理及两组独立配对核验通过，价格未知。未执行本组NQ迁移或逐题离线重评分。证据见local_runs/20261118-jiuwen-paired-32-01/RESULTS.md和evidence；详细记录续C开发与验证记录。

本组控制镜像复用了另一窗口已授权的执行清理修复（B_20261118_1646_execution-cleanup-windows），Target资源实现与resource-04一致；公共component batch20未被本组使用，冻结Recipe已核实覆盖为8。

用户授权检查当前改动、本地提交、整合远端并推送。提交前按corsi-review核对装配、资源加载、Guard、Task/Worker隔离、快照与迁移以及既有清理修复。当前src/library、锁文件及实验配置与已安装paired32-cleanup-01候选逐文件哈希一致。首次回归302 passed、27 failed：旧text断言、缺少prompt的负例夹具、结构化校验前置与公共batch20未同步。转jw-dev仅修正测试，旧text扩权负例显式构造合法旧策略及匹配绑定，保持拒绝断言；没有放宽生产校验或改变运行实现。

最终冻结安装镜像禁网、复制当前测试与配置到Linux临时目录，329 passed、19 subtests passed（19.40秒），覆盖tests/test_jiuwenswarm*.py、test_experiment_composition.py及kernel清理/执行测试。证据：local_runs/20261119-prepush-review/evidence/prepush-tests-accepted.xml；前两轮失败收据保留。未运行格式化或静态检查，未读改根.env，未新增付费调用。检视范围内未发现可确认的阻断问题；诊断失败可靠性与未接入tool/code仍为已知限制，不以本次回归声称修复。

本地先提交9eecb92（已有清理修复）及e362e1c（多资源适配、测试及文档）。fetch发现远端前进到6b0fed8，新增RSI Lab两项提交；合并无文本冲突。核实_legacy目录仍受Git跟踪，原pilot引用有效，撤回基于“目录已删除”误判做的本地临时模板调整，不恢复或删除兼容目录。Windows检出冒号历史路径警告经git write-tree核对：相应79条记录全部保留，RSI树无改动。

合并后的Linux源码/库/插件及配置在同一锁定验证环境禁网回归：371 passed、19 subtests passed、4 skipped（27.12秒）。额外覆盖model_client、RSI Lab目录/导入/实验助手/模板及LaTeX接口。唯一必要调整是远端LaTeX纯参数测试显式传入user，避免不相关Docker探测；Docker模式选择仍有独立Runner用例，不改生产逻辑。跳过项为Windows打开文件替换、两项缺独立artifact-runtime镜像的真实执行及缺paper-tex:min镜像的真实编译；不能称为这些路径已验证。收据：local_runs/20261119-prepush-review/evidence/merged-tests-accepted.xml。Pydantic依赖弃用警告保留，未放宽检查。远端共享HTTP客户端关闭项与当前锁定依赖通过无网络模型适配测试；不声称新增付费链路复测。

### JiuwenSwarm 运行文件归入后端包

原记录 `F_20261119_1153_jiuwenswarm-runtime-layout`，作者 zhangzhongteng。

#### 运行契约盘点与决策

迁移前，连续会话通过旧适配模块的 `__file__` 推导入口。兼容模块返回的是 runner，实际启动文件仍在 `targets/`。在基线调用连续会话驱动的入口定位并尝试打开该文件，得到 `FileNotFoundError`。普通任务使用了另一条显式路径，因此两条启动路径可以独立出错。

| 原文件（位于 `adapters/targets/`） | 原消费方及迁移后的职责 |
|---|---|
| `_jiuwenswarm_entry.py` | runner 以 `python -B <entry> --run-json -` 启动。连续会话另用 `--query-json -` 查询历史，原先按兼容模块推导文件路径。两者现共享后端提供的 `runtime/entry.py`。 |
| `_jiuwenswarm_output.py` | 独立进程载入输出投影。迁至 `runtime/output.py` 并参与连续会话实现身份。 |
| `_jiuwenswarm_profile.py` | runner 部署 Rail，生成的 Rail 按模块名导入。生成代码从 `_jiuwenswarm_profile` 改为导入 `runtime.profile`，与独立进程使用同一包。 |
| `_jiuwenswarm_prompt_guard.py` | 进程入口安装 SDK 守卫，Rail 消费其 attestation。部署时冻结该文件的 SHA。 |
| `_jiuwenswarm_skill_tools.py` | Skill profile 生成资源清单，守卫校验真实工具读取。文件仅加入 Skill profile 的清单。 |
| `_jiuwenswarm_container.py` | Broker 经镜像中的 Python 执行引导代码，导入 `corsi.agents.jiuwenswarm.container_entry:main`。入口校验同版本身份并转发给 runner。 |

启动路径和文件列表由后端提供。独立解释器只加载随进程运行的包，可继续使用锁定的上游环境。Runner、部署清单和守卫共享 profile 文件成员定义，避免控制端与执行端各维护一套文件名。兼容适配模块继续映射到原 runner 对象。带迁移前 profile 身份的运行需使用原版本执行，新控制端和 Task 镜像需成对更新。

#### 验证

- 仓库 Python 环境中，定向用例通过 360 项及 19 个子测试，跳过 60 项。公共 Target 用例覆盖 A/B 快照和显式零 Skill，连续会话离线用例检查实际命令引用的入口文件，profile 用例独立对照两个部署清单的 SHA。
- 使用仓库 Dockerfile 构建 `linux/amd64` 的 `corsi-jiuwenswarm:runtime-worktree`。镜像安装当前 worktree 的 wheel，并按原有要求锁定 JiuwenSwarm 及其依赖。原生测试和 Broker 以该镜像运行，均使用本地 HTTP 模型服务。
- `test_prompt_loading_and_session_isolation` 通过公共 AgentTarget 运行 A、B 快照。本地服务分别收到各自的提示词，返回结果保留快照及任务编号，两次进程的会话与关闭记录也分别核对。
- `test_continuous_session_starts_runtime_and_resumes_history` 通过真实进程执行两轮并查询历史，保持同一原生会话 ID。Broker 的 6 个用例覆盖新容器入口，以及 Skill 正文读取、错误和取消时的资源回收。
- 原 Experiment 集成用例在相同 Linux 环境的基线也因断言 `agent.yaml` 不存在而失败。本次将该断言改为检查文件中的显式零 Skill、零工具。
- Linux 定向验收合计覆盖 25 个原生集成用例。首轮通过其中 16 项，修正测试接线与基线已有断言后，9 项复验均通过。故障注入的 7 个用例独立核对本地模型服务收到零请求。公共 Experiment 恢复沿用原评估记录，模型请求总数没有增加。

### Jiuwen文本策略实现摘要未在Experiment准备前冻结

原记录 `B_20261117_2210_jiuwenswarm-profile-freeze`，作者 longyongliu。

#### 现象与发现

首次候选的六项doctor/offline prepare均结束且零模型调用，但独立读取prepared Recipe/resolved config发现只有prompt_profile，没有prompt_profile_identity。验收器正确拒绝该候选，未启动付费。旧批次local_runs/20261117-qa-text-aligned保留失败attempt、镜像及Broker零调用收据，状态rejected_missing_frozen_profile_identity。

#### 根因

Target normalizer能生成且核验摘要，native_options、Broker、Task入口也能拒绝漂移；但scenarios/experiment.py `_validate_config`调用normalize_native后丢弃返回，冻结的仍是原agent.target。plan/profile、harness._recipe及prepare_profile沿用该原值；identity直到SnapshotHarness执行时才生成。只有normalizer往返与Target边界测试，不能证明公开Experiment已持久化字段。首次只读检视也据此过早推断冻结完整，后由prepared独立证据证伪，复查报告已更正。

#### 修复决策

在C `_validate_config`中，仅Jiuwen qa Target将normalized identity复制回agent.target，发生在V1配置和V2 composition SHA之前。保留原normalizer对既有身份漂移的拒绝，不普遍写入其它默认值，不改变Mini/Worker配置形态。无A/B修改，无执行/评分绕过。

不通过放宽prepared验收、执行时临时补身份或覆盖旧输出解决。修复重新冻结r2目录、新wheel、三个不可变镜像ID与八份新输入。运行恢复和直接Recipe仍按原normalization核验。只读复查未发现恢复绕过。

#### 回归与证据

新增六Benchmark公开V2 load/plan/Recipe的identity相等，以及保存V1 config后helper代码漂移拒绝；源相关109项通过。r2安装后313 tests及19subtests通过，三镜像src203/library107逐文件一致且导入源为site-packages。独立prepared重验六正式180题与两冒烟2题通过，flat config/Recipe/recomposition identity均等于安装产物；Broker与模型执行仍0。详细XML/命令见local_runs/20261117-qa-text-aligned-r2及C开发记录§92。

这条历史故障记录证明公共准备的身份冻结缺口已修复。原生最终消息、真实模型及分数证据见本篇的[文本策略验证](#jiuwenswarm-文本提示策略基础配置与最终输入核验)（原 `F_20261117_2150_jiuwenswarm-text-profile`）。

#### 可复用约束

见[S_15 §12](../specs/corsi/S_15_agent-components.md#12-jiuwenswarm-可信文本提示策略)：可信实现身份须在公开配置哈希前持久化，并从独立prepared文件验证。仅验证normalizer返回或执行前补值不足以证明准备阶段已冻结；后续改变装配路径须重验public load/plan/materialize和恢复链路。

### 2026-11-30 当前任务交接

固定和源码 Task 包装归 Target 适配器，Worker 的可信模板和 ask/edit 归 Worker 适配器。Target 与连续会话 Driver 均启动 `runtime/run_agent.py`。改名前的镜像和源码环境回执保留原路径与摘要。 共享协议的验证及环境见[公共实施](F_20261130_1232_harness-runtime-liteagent.md#框架任务入口与后端启动交接)。

C1 节点为 `tests/agents/jiuwenswarm/test_jiuwenswarm_adapter.py::ResourceTests::test_loaded_upstream_modules_must_come_from_selected_sources`、`tests/adapters/workers/continuous_session/test_continuous_session_jiuwenswarm.py::test_two_turns_resume_one_id_and_bind_new_parent`、`tests/agents/jiuwenswarm/test_source_target.py::test_source_configuration_freezes_image_and_environment`。Driver 用进程替身验证命令路径和两轮会话恢复。
C2 节点为 `tests/agents/jiuwenswarm/test_task_environment.py::test_container_entry_projects_only_native_model_fields_and_fixed_environment`、`tests/adapters/workers/jiuwenswarm/test_broker_worker.py::test_task_uses_trusted_template_not_candidate_agent`，以及 `test_source_target.py::test_source_publication_reuses_and_restores_receipt[current]`、`[pre-rename]`、`[baseline]`。审查返修补 `tests/adapters/broker/test_jiuwenswarm_broker.py::test_jiuwen_payload_excludes_private_data_and_host_environment`，核对入口顺序及任务包。

真实 Docker 验证使用 `CORSI_JIUWEN_TASK_IMAGE=corsi-entry-migration-jiuwenswarm:local`（`2712a905bf66`），真实 Process CLI 与本地模型替身。固定 Target `tests/integration/sandbox/test_jiuwenswarm_broker_native.py::test_real_jiuwen_broker_prompt_answer_usage_and_cleanup`，Worker `tests/integration/sandbox/test_jiuwenswarm_unified_harness.py::test_real_broker_worker_edits_native_files_and_cleans_up`，最新两节点 2 通过，30.05 秒，分别耗时 14.52 秒和 15.48 秒。上一镜像复测曾出现只新增 `new.txt` 而未更新 `editable.txt` 的 Worker 失败，重跑两项写回均通过。原生连续会话未在本轮重跑。

以 `CORSI_JIUWEN_BASELINE_TASK_IMAGE=corsi-entry-baseline-jiuwenswarm:local`（`5b9bfed22f9f`）运行 `tests/integration/sandbox/test_jiuwenswarm_broker_native.py::test_real_jiuwen_broker_prompt_answer_usage_and_cleanup[baseline-frozen]`，使用由 `git archive e79e6b48` 构建的 wheel，冻结身份经规范化保留并由旧镜像核验，真实任务通过，15.28 秒。与 `tests/integration/sandbox/test_jiuwenswarm_unified_harness.py::test_real_source_candidate_a_b_a_is_loaded_without_polluting_baseline` 同组，2 通过，95.33 秒。源码节点用候选镜像已安装的可信上游准备 `CORSI_JIUWEN_SOURCE_ENVIRONMENT`，三次真实执行只在 B 观察到源码和外围标记，基线字节保持原样，79.98 秒。首次尝试两处失败来自测试前提。基线节点补可信网关选项，源码节点改用当前 `jiuwenswarm/` 候选根。

仓外安装同轮 wheel 后运行 `tests/integration/sandbox/test_jiuwenswarm_unified_harness.py::test_installed_public_experiment_scores_and_resumes[False]`，1 通过，21.27 秒。固定版公开 `corsi evaluate` 完成评分，`--resume` 沿用归档及指标，模型请求数未增加。
