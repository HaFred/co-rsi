# Add an evolution algorithm

[Write an Operator](write-operator.md) covers the policy for a single stage. [Write an Orchestrator](write-orchestrator.md) covers stage order and control flow. This guide combines those pieces into an evolution algorithm, from mapping its steps to checking the resulting run. [Module and interface reference](../reference/README.md)

## Where the files belong

```text
CO-RSI/
├── library/
│   ├── operators/
│   │   ├── select/
│   │   ├── rollout/
│   │   ├── diagnose/
│   │   ├── optimize/
│   │   ├── filter/
│   │   ├── gate/
│   │   ├── experience/
│   │   └── score/
│   ├── orchestrators/
│   │   ├── __init__.py
│   │   └── <algorithm>/
│   ├── catalogs.py
│   └── recipes/
│       └── <algorithm>.yaml
├── src/corsi/kernel/
│   └── registry.py
├── tests/
│   ├── library/
│   │   ├── operators/<stage>/
│   │   └── orchestrators/
│   └── integration/
│       ├── pipelines/
│       └── recovery/
├── experiments/
├── examples/
└── local_runs/
```

Stage policies live under `operators/`. Add an orchestrator package if the method needs new control flow. Register generic operators in the kernel registry and domain-specific operators in the library catalog. Keep method templates in `library/recipes/`, independent research comparisons in `experiments/` and official use cases in `examples/`. Use `local_runs/` for untracked experiments and output.

## Decide whether the algorithm needs a new Orchestrator

| Case | How to decide | What to implement | Example |
| --- | --- | --- | --- |
| Change a stage policy | The method follows Select → Rollout → Diagnose → Optimize → Filter → Gate, or fits an existing flow such as `batch`, `default`, `population`, `ace` or `ahe`. | Implement the new stage policies and bind them in YAML. | [OPRO uses the batch orchestrator](../../../library/recipes/opro.yaml) |
| Change control flow | Existing flows cannot express the required loops, parallel branches, population updates, state across attempts, skipped stages or stopping conditions. | Implement the necessary policies and compose them in a new Orchestrator. | [GEPA orchestrator](../../../library/orchestrators/gepa/orchestrator.py) · [GEPA recipe](../../../library/recipes/gepa.yaml) |

## Step 1. Map the algorithm to stages

Match each step to a [stage interface](../../../src/corsi/contracts/interfaces.py) and identify its inputs and result.

| Stage | Directory | Base class | Method and result |
| --- | --- | --- | --- |
| **Select** | `library/operators/select/` | `SelectOperator` | `select(versions, history, ctx) -> Selection \| ParentSelection` |
| **Rollout** | `library/operators/rollout/` | `RolloutOperator` | `plan_rollout(parent, train_tasks, cached_results, ctx) -> RolloutPlan` |
| **Diagnose** | `library/operators/diagnose/` | `DiagnoseOperator` | `diagnose(parent, rollout, ctx) -> DiagnosisReport` |
| **Optimize** | `library/operators/optimize/` | `OptimizeOperator` | `optimize(candidate, diagnosis, ctx) -> None` (edits the `CandidateWorkspace`) |
| **Filter** | `library/operators/filter/` | `FilterOperator` | `check(parent, candidate, diff, rollout, ctx) -> Decision` |
| **Gate** | `library/operators/gate/` | `GateOperator` | `decide(candidate_val, parent_val, ctx) -> Decision` |

Two additional interfaces are available. `ExperienceOperator` in `experience/` summarizes experience across attempts. `BatchScoreOperator` in `score/` plans batch scoring. Reuse existing implementations where they fit the method.

## Step 2. Implement the Operators

Place each new module in its stage directory.

1. Validate and normalize configuration in `normalize_config(cls, config, *, base_dir)` with helpers from `corsi.substrate.configuration`.
2. Declare `retry_safe = True` for policies that only read fixed inputs and have no external side effects. When Diagnose and Optimize share a plan format, declare `provided_plan_formats` on the producer and `required_plan_format` on the consumer.
3. Use the managed objects supplied to the stage, such as `ScopeView`, `CandidateWorkspace` and `ctx.model`. Access candidate files through their scoped interfaces.

For example, save this diagnostic policy in `library/operators/diagnose/my_diagnoser.py`.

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
        # parent: ScopeView (files visible within Scope)
        # rollout: EvalReport (public Train feedback)
        # ctx: DiagnoseContext (includes ctx.model, ctx.experiences and ctx.config)
        return DiagnosisReport(
            parent_snapshot_id=parent.snapshot_id,
            summary="Diagnostic summary",
            plan=json.dumps({"format": "my_algo.v1", "top_k": self.top_k}),
        )
```

See [Write an Operator](write-operator.md) for a complete stage implementation and binding example.

## Step 3. Compose stages in an Orchestrator if the flow is new

Skip this step when reusing a built-in flow. For a custom flow, create a package under `library/orchestrators/my_algo/` using the [GEPA package](../../../library/orchestrators/gepa/) as a reference.

- In `config.py`, implement `normalize_config(config)` and `prepare(config, **requirements)`. The latter returns the normalized configuration, identity metadata and per-task scoring flag. When the orchestrator needs neither extra identity metadata nor per-task scores, use `return normalize_config(config), {}, False`.
- In `orchestrator.py`, implement `Orchestrator`. Override `DefaultOrchestrator.attempt()` to change one attempt. For a different outer loop or population management, see the population orchestrator’s `run(ctx)`.

Access each stage through its Recipe binding in `runtime.operators` and schedule it with `runtime.call()`. Give each logical call a stable key such as `f"{attempt}:diagnose"`. Recovery checks the call inputs and implementation identity before reusing a committed result. End each attempt explicitly with `runtime.finish_attempt()` or `runtime.conclude_gate()`. This excerpt shows the first three calls.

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
        # Continue with Optimize, Filter and Gate, then finish the attempt.
```

Use the module-level declarations `configurable_operators`, `required_operators` and `fixed_operators` to specify which stages users can configure, which must be present and which bindings the algorithm fixes. [Stage binding and validation](../../../src/corsi/orchestration/assembly.py)

## Step 4. Register short names

1. Register a generic Operator in [the built-in registry](../../../src/corsi/kernel/registry.py) with its stage, short name matching `[a-z][a-z0-9_]*`, module path and class name. For the example, register `my_diagnoser` in the Diagnose stage. For domain policies, use the appropriate [catalog](../../../library/catalogs.py), or bind a module and class explicitly with `module` and `name`.
2. If you created an Orchestrator, add its entry module to [BUILTINS](../../../library/orchestrators/__init__.py).

```python
BUILTINS = {
    # Keep the existing entries.
    "my_algo": "library.orchestrators.my_algo.orchestrator",
}
```

## Step 5. Write the method Recipe template

Save the algorithm defaults in `library/recipes/my_algo.yaml`. The template binds the orchestrator and the default policy for each stage. [GEPA template](../../../library/recipes/gepa.yaml)

```yaml
orchestrator:
  use: my_algo          # or default
  config: {}  # Orchestrator parameters, if needed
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

In a complete Recipe, replace the top-level `orchestrator` with the template binding and merge the `loop` fields. Configure Scope, Target, Benchmark and any required Worker for the task.

## Step 6. Verify the algorithm at three levels

1. **Offline Operator tests.** In `tests/library/operators/<stage>/`, use fixed inputs such as an `EvalReport`, a test workspace or a `SimpleNamespace` to check normal results, boundary cases and configuration validation.
2. **Integration and recovery.** Use `uv run pytest` with the [pipeline tests](../../../tests/integration/pipelines/test_basic_operator_pipeline.py), orchestrator tests and [recovery tests](../../../tests/integration/recovery/). Check the events written to `archive.jsonl`. Interrupt after a managed call commits, resume with `resume_run()` and verify that the committed step is reused without repeating model calls or evaluations.
3. **CLI run.** Prepare a small experiment under `local_runs/`, for example two Train tasks, one Validation task, one Test task and `max_attempts: 1`. Substitute your configuration and output paths below.

```sh
uv run corsi doctor --experiment local_runs/my-experiment.yaml --components --format json
uv run corsi run --config local_runs/my-experiment.yaml --output local_runs/my-run --audit-final
```

Inspect `input/recipe.yaml` in the output directory for the effective bindings. In `run/archive.jsonl`, check the stage `call_result` records and the attempt’s `attempt_finished` outcome.

## Before publishing

| Item | Where | What to check |
| --- | --- | --- |
| Operators and config normalization | `library/operators/<stage>/` | Follow the stage interface and respect Scope. |
| Custom orchestration | `library/orchestrators/<algorithm>/` | Call bound stages through the runtime using stable keys. |
| Operator discovery | Kernel registry or library catalog | Resolve each short name or import the explicit module and class. |
| Orchestrator discovery | `library/orchestrators/__init__.py` | Register the entry module in `BUILTINS`. |
| Method template | `library/recipes/<algorithm>.yaml` | Supply the default stage combination. |
| Distribution and documentation | `pyproject.toml` and the [supported components list](../reference/supported-components.md) | Include required non-Python resources in the wheel and document the supported method. |
