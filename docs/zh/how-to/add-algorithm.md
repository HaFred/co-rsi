# 接入新算法：从步骤拆分到配方验证的端到端指南

[开发 Operator](write-operator.md) 和 [开发 Orchestrator](write-orchestrator.md) 分别介绍了单个阶段策略和阶段控制流的写法。本文给出把一个完整的新演进算法接入 CO-RSI 的端到端路径，串联「步骤拆分 → 算子实现 → 编排器组装 → 注册发现 → 配方沉淀 → 分层验证」全流程。 [模块与接口参考](../reference/README.md)

## 合入目录总览

在动手写代码前，先明确新算法的各类文件在仓库中的合入位置：

```text
Co-RSI/
├── library/
│   ├── operators/
│   │   ├── select/                   # SelectOperator 实现
│   │   ├── rollout/                  # RolloutOperator 实现
│   │   ├── diagnose/                 # DiagnoseOperator 实现
│   │   ├── optimize/                 # OptimizeOperator 实现
│   │   ├── filter/                   # FilterOperator 实现
│   │   ├── gate/                     # GateOperator 实现
│   │   ├── experience/               # （可选）ExperienceOperator 实现
│   │   └── score/                    # （可选）BatchScoreOperator 实现
│   ├── orchestrators/
│   │   ├── __init__.py               # BUILTINS 注册新编排器短名（如需要）
│   │   └── <算法名>/                 # （如需要新控制流）config.py + orchestrator.py
│   ├── catalogs.py                   # 领域专用算子注册入口（如论文 / CANNBench）
│   └── recipes/
│       └── <算法名>.yaml             # 算法默认配方模板
├── src/corsi/kernel/
│   └── registry.py                   # builtin_registry() 注册通用内置算子短名
├── tests/
│   ├── library/
│   │   ├── operators/<阶段>/         # 各阶段 Operator 单元测试
│   │   └── orchestrators/            # Orchestrator 策略与配置测试
│   └── integration/
│       ├── pipelines/                # 端到端管道运行测试
│       └── recovery/                 # 中断恢复与步骤复用测试
├── experiments/                      # （可选）独立研究对照配置
├── examples/                         # （可选）官方标杆用例
└── local_runs/                       # 本地临时实验配置与输出目录（不提交 Git）
```

---

## 先做架构决策：要不要写新的 Orchestrator？

拿到一个新算法时，先区分算法里的**单步策略**和**控制流**：

| 情况 | 判断标准 | 需要改哪些地方 | 参考模板 |
| --- | --- | --- | --- |
| **只换策略（常见）** | 算法仍沿用单线六阶段闭环（`Select → Rollout → Diagnose → Optimize → Filter → Gate`），或可直接复用 `batch`（如 OPRO）/ `default` / `population` / `ace` / `ahe` 的控制流 | 只需把新步骤写成对应阶段的 `Operator`，在 YAML 中组合即可 | [OPRO 配方](../../../library/recipes/opro.yaml) |
| **新控制流** | 现有编排器无法表达所需的循环结构、多分支并行、群体维护、跨轮状态传递、阶段跳过或自定义停止条件 | 实现所需阶段的 `Operator` + 在 `library/orchestrators/` 新建 `Orchestrator` 串联槽位 | [GEPA 编排器](../../../library/orchestrators/gepa/orchestrator.py) · [GEPA 配方](../../../library/recipes/gepa.yaml) |

---

## 第一步：按六阶段拆分算法

将算法的每一步映射到 [阶段接口](../../../src/corsi/contracts/interfaces.py) 中对应的抽象基类（ABC），明确输入、输出与目录归属：

| 阶段 | 目录位置 | 继承基类 | 核心方法与产出 |
| --- | --- | --- | --- |
| **Select** | `library/operators/select/` | `SelectOperator` | `select(versions, history, ctx) -> Selection \| ParentSelection` |
| **Rollout** | `library/operators/rollout/` | `RolloutOperator` | `plan_rollout(parent, train_tasks, cached_results, ctx) -> RolloutPlan` |
| **Diagnose** | `library/operators/diagnose/` | `DiagnoseOperator` | `diagnose(parent, rollout, ctx) -> DiagnosisReport` |
| **Optimize** | `library/operators/optimize/` | `OptimizeOperator` | `optimize(candidate, diagnosis, ctx) -> None`（操作 `CandidateWorkspace`） |
| **Filter** | `library/operators/filter/` | `FilterOperator` | `check(parent, candidate, diff, rollout, ctx) -> Decision` |
| **Gate** | `library/operators/gate/` | `GateOperator` | `decide(candidate_val, parent_val, ctx) -> Decision` |

> 可选阶段：`experience/`（`ExperienceOperator` 跨轮经验总结）和 `score/`（`BatchScoreOperator` 批量打分规划）。已有标准实现可直接在配方中复用，不必全部重写。

---

## 第二步：实现各阶段的 Operator

在对应阶段目录下新增模块。一个规范的 Operator 通常包含三部分：

1. **配置校验 `normalize_config(cls, config, *, base_dir)`**：使用 `corsi.substrate.configuration` 中的校验工具归一化配置项。
2. **契约声明（可选）**：
   - 无外部副作用、只读固定输入的算子设置 `retry_safe = True`；
   - 若 `Diagnose` 与 `Optimize` 约定固定格式的诊断载荷，分别声明 `provided_plan_formats` 与 `required_plan_format`。
3. **核心逻辑方法**：只读写框架传入的受管对象（如 `ScopeView`、`CandidateWorkspace`、`ctx.model`），不绕过 Scope 直接读写宿主机路径。

以一个自定义诊断算子 `library/operators/diagnose/my_diagnoser.py` 为例：

```python
import json

from corsi.contracts.interfaces import DiagnoseOperator
from corsi.contracts.models import DiagnosisReport
from corsi.substrate.configuration import fields, integer


class MyDiagnoser(DiagnoseOperator):
    provided_plan_formats = ("my_algo.v1",)
    retry_safe = True

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        result = fields(config, {"top_k": 5})
        integer(result["top_k"], "top_k", 1)
        return result

    def __init__(self, top_k=5):
        self.top_k = top_k

    def diagnose(self, parent, rollout, ctx):
        # parent: ScopeView（仅含 Scope 可见文件）
        # rollout: EvalReport（训练任务公开反馈）
        # ctx: DiagnoseContext（含 ctx.model / ctx.experiences / ctx.config）
        return DiagnosisReport(
            parent_snapshot_id=parent.snapshot_id,
            summary="Diagnostic summary",
            plan=json.dumps({"format": "my_algo.v1", "top_k": self.top_k}),
        )
```

各阶段详细写法与绑定示例见 [开发 Operator](write-operator.md)。

---

## 第三步：（如需新控制流）编写 Orchestrator 串联算法

如果复用 `default` 等内置编排器，可跳过本步。

在 `library/orchestrators/my_algo/` 下新建包（参考 [GEPA 目录](../../../library/orchestrators/gepa/)）：

- `config.py`：实现 `normalize_config(config)` 和 `prepare(config, **requirements)`，前者校验编排器参数，后者返回归一化配置、身份元数据和是否需要逐任务评分的布尔值。若无需额外身份元数据和逐任务评分，可写为 `return normalize_config(config), {}, False`。
- `orchestrator.py`：实现 `Orchestrator` 类。若只需定制单轮内部流程，可继承 `DefaultOrchestrator` 覆写 `attempt()`；若需要控制外层循环或群体维护，可参考 `PopulationOrchestrator` 同时实现 `run(ctx)`。

编写 Orchestrator 时遵守三条铁律：

1. **只依赖槽位，不直接 `import` 具体 Operator**：通过 `runtime.operators.<阶段>` 获取配方注入的受管算子，用 `runtime.call(...)` 调度执行。这样同一套编排逻辑可以自由替换任意阶段的 Operator 做消融实验。
2. **为每一步传入稳定的 `key`**：例如 `f"{attempt}:diagnose"`。中断恢复时，内核会按 `key` 核对输入和实现身份并复用已提交结果。
3. **显式提交轮次终态**：每轮结束调用 `runtime.finish_attempt(...)` 或 `runtime.conclude_gate(...)`。

```python
# library/orchestrators/my_algo/orchestrator.py
from library.orchestrators.default import DefaultOrchestrator
from .config import normalize_config, prepare


class Orchestrator(DefaultOrchestrator):
    def attempt(self, runtime, attempt, versions, history):
        ctx = runtime.context(attempt)
        ops = runtime.operators

        choice = runtime.call(
            ops.select,
            key=f"{attempt}:select",
            stage_input=dict(
                attempt=attempt,
                versions=runtime.versions(versions),
                history=tuple(history),
                ctx=ctx,
            ),
        )
        parent = choice.parent_id

        report = runtime.call(
            ops.rollout,
            key=f"{attempt}:rollout",
            stage_input=runtime.rollout_input(attempt, parent, ctx),
        )
        diagnosis = runtime.call(
            ops.diagnose,
            key=f"{attempt}:diagnose",
            stage_input=dict(attempt=attempt, parent=parent, report=report, ctx=ctx),
        )
        # 后续继续调用 ops.optimize / ops.filter / ops.gate，并调用 finish_attempt / conclude_gate
```

如果该编排器不需要全部 6 个阶段，或某些阶段必须固定由算法指定、不允许用户在 YAML 中覆盖，可在模块顶部声明 `configurable_operators`、`required_operators` 或 `fixed_operators`。装配器会在加载配置时自动校验。 [阶段绑定与校验](../../../src/corsi/orchestration/assembly.py)

---

## 第四步：注册名称

让系统可以通过短名（`use: ...`）发现你的组件：

1. **注册 Operator**：
   - **通用算子**：在 [内置算子注册表](../../../src/corsi/kernel/registry.py) 的 `builtin_registry()` 中登记短名（须满足 `[a-z][a-z0-9_]*`）、模块路径和类名。
   - **领域专用算子**：在 [领域目录](../../../library/catalogs.py) 对应注册函数中添加条目，或在实验 YAML 中用 `module` + `name` 显式引用。
2. **注册 Orchestrator**（如果新建了编排器）：
   - 在 [编排器入口](../../../library/orchestrators/__init__.py) 的 `BUILTINS` 字典中添加映射：

```python
BUILTINS = {
    # 保留已有注册项
    "my_algo": "library.orchestrators.my_algo.orchestrator",
}
```

---

## 第五步：编写 Recipe 配方模板

在 `library/recipes/my_algo.yaml` 保存算法的默认配方（参考 [GEPA 配方](../../../library/recipes/gepa.yaml)），把编排器和各阶段默认算子绑定在一起：

```yaml
orchestrator:
  use: my_algo          # 或 default
  config: {}  # 按需填写编排器超参
  operators:
    select:
      use: greedy_best
    rollout:
      use: full_or_random_sampler
    diagnose:
      use: my_diagnoser
      config:
        top_k: 5
    optimize:
      use: direct_llm_patch
    filter:
      use: syntax_check
    gate:
      use: simple_hillclimb_gate
loop:
  run_seed: 42
```

在完整 Recipe 中，用模板替换顶层 `orchestrator`，合并 `loop` 字段，再按任务设置 Scope、Target、Benchmark 和所需的 Worker。

---

## 第六步：分层验证

按从快到慢的顺序分三层验证新算法，并把对应测试合入 `tests/`：

1. **Operator 离线单测（`tests/library/operators/<阶段>/`）**：用固定构造的输入（如 `SimpleNamespace`、`EvalReport` 或测试工作区）验证每个 Operator 的正常输出、边界条件与配置校验。
2. **集成与断点恢复测试（`tests/library/orchestrators/`、`tests/integration/pipelines/`、`tests/integration/recovery/`）**：参考 [基础管道测试](../../../tests/integration/pipelines/test_basic_operator_pipeline.py) 与 [恢复测试目录](../../../tests/integration/recovery/)，使用 `uv run pytest` 验证：
   - 完整流程能正常推进并写入预期的 `archive.jsonl` 事件；
   - 在某次 `runtime.call(...)` 提交后模拟异常中断，再通过 `resume_run()` 恢复时，已提交步骤按 `key` 正确复用且不会重复调用模型或评测。
3. **公开入口端到端核验（`local_runs/`）**：用最小样本量（例如 `train: 2, val: 1, test: 1`，`max_attempts: 1`）通过 CLI 跑通一次真实实验。以下命令假设实验配置保存在 `local_runs/my-experiment.yaml`：

```sh
uv run corsi doctor --experiment local_runs/my-experiment.yaml --components --format json
uv run corsi run --config local_runs/my-experiment.yaml --output local_runs/my-run --audit-final
```

检查输出目录中的 `input/recipe.yaml`（确认实际生效的编排器与算子绑定）和 `run/archive.jsonl`（确认各阶段 `call_result` 与 `attempt_finished` 终态）。

---

## 上线前核对清单

| 检查项 | 对应文件 / 位置 | 说明 |
| --- | --- | --- |
| 算子实现与 `normalize_config` | `library/operators/<阶段>/` | 遵循对应阶段 ABC，不越权访问 Scope 外路径 |
| 编排器（如需要） | `library/orchestrators/<算法>/` | 通过 `runtime.operators` 调用，使用稳定 `key` |
| 算子注册 | `src/corsi/kernel/registry.py` 或 `library/catalogs.py` | 注册短名或确认显式 `module/name` 可导入 |
| 编排器注册（如需要） | `library/orchestrators/__init__.py` | 在 `BUILTINS` 注册入口模块 |
| 方法配方模板 | `library/recipes/<算法>.yaml` | 提供开箱即用的默认算子组合 |
| 打包与文档清单（若对外发布） | `pyproject.toml` · `docs/zh/reference/supported-components.md` | 确保非 `.py` 资源打入 wheel 且支持清单同步 |
