# Write an Operator and verify a stage policy

This guide implements a Filter called `PromptLengthLimit`, binds it to SearchQA and checks its decision in the run archive.

## Choose the stage

| Stage | Question | Input | Result |
| --- | --- | --- | --- |
| Select | Which version starts the attempt? | Eligible versions and attempt history | A single-parent `Selection` or a multi-parent `ParentSelection` |
| Rollout | Which Train tasks should run? | Parent, Train tasks and reusable results | A `RolloutPlan` for execution or reuse |
| Diagnose | What does the Train evidence reveal? | Visible parent files and Train report | A `DiagnosisReport` |
| Optimize | Which resources should change? | Candidate workspace and diagnosis | Workspace edits captured in a snapshot and diff |
| Filter | Can the candidate proceed to evaluation? | Parent, candidate, diff and Train report | A `Decision` |
| Gate | Should the evaluated candidate be admitted? | Comparable candidate and parent Validation reports | A `Decision` used to commit the outcome |

A prompt length limit can be checked before Validation, so it belongs in Filter. A minimum Validation score belongs in Gate. [Stage interfaces](../../../src/corsi/contracts/interfaces.py)

## Define observable behavior

Read `prompts/system.md` from the candidate and compare its UTF-8 byte length with `max_bytes`. With a limit of 3, `好` passes at exactly three bytes and `好!` fails at four. Reject a missing or empty file.

## Implement the Filter

Save this module as `library/operators/filter/prompt_length.py` in the source checkout.

```python
from corsi.contracts.interfaces import FilterOperator
from corsi.contracts.models import Decision
from corsi.substrate.configuration import fields, integer


class PromptLengthLimit(FilterOperator):
    retry_safe = True

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        result = fields(config, {"max_bytes": 2048})
        integer(result["max_bytes"], "max_bytes", 1)
        return result

    def __init__(self, max_bytes=2048):
        self.max_bytes = max_bytes

    def check(self, parent, candidate, diff, rollout, ctx):
        prompt = candidate.files.get("prompts/system.md")
        if not prompt:
            return Decision(False, "System prompt is missing")
        size = len(prompt)
        return Decision(size <= self.max_bytes, f"System prompt is {size} bytes")
```

Assembly calls `normalize_config()` to validate the fields and the positive integer limit, then constructs the Filter with those values. The five arguments to `check()` supply the visible parent and candidate files, saved changes, Rollout report and Filter context. This policy reads snapshot bytes through `candidate.files`.

When `Decision.accepted` is true, the candidate can proceed to Validation. On rejection the default orchestrator ends the attempt and the reason is archived. Repeating this read-only decision on the same inputs has no external side effects, so the example declares `retry_safe = True`.

## Bind the Filter to SearchQA

Create `local_runs` at the repository root. Copy the [official experiment](../../../examples/searchqa_harness/searchqa.yaml) to `local_runs/operator-demo.yaml`. Replace the complete nodes at `orchestrator.operators.rollout`, `orchestrator.operators.filter` and `evolution.modules`. Update the other fields at the paths shown below. This binds the Filter by module and class, limits editing to the system prompt and reduces the experiment to one attempt.

```yaml
name: searchqa-prompt-length
benchmark:
  counts: {train: 2, val: 1, test: 1}
training: null
loop:
  max_attempts: 1
evolution:
  editable_components: [prompt]
  modules:
    instructions: [prompts/system.md]
orchestrator:
  operators:
    rollout:
      use: full_or_random_sampler
    filter:
      module: library.operators.filter.prompt_length
      name: PromptLengthLimit
      config:
        max_bytes: 2048
```

Scope constrains writes in the candidate workspace. The Filter then checks the resulting candidate. When allowing edits to code, tools or configuration, consider the checks supplied by the template’s ResourceGuard. [Scope and snapshots](../explanation/evolution-process.md)

## Verify the policy at two levels

### Check decisions on fixed candidates

Run this from the repository root before making any model calls.

```sh
uv run --locked python - <<'PY'
from types import SimpleNamespace
from library.operators.filter.prompt_length import PromptLengthLimit

policy = PromptLengthLimit(max_bytes=3)
for content, accepted in [(None, False), ("", False), ("A", True), ("好", True), ("好!", False)]:
    files = {} if content is None else {"prompts/system.md": content.encode("utf-8")}
    verdict = policy.check(None, SimpleNamespace(files=files), (), None, None)
    assert verdict.accepted is accepted, (content, verdict)
    print(repr(content), verdict.accepted, verdict.reason)
PY
```

The five cases exercise a missing file, an empty file and lengths below, at and above the limit.

### Check the binding, call and rejection through the CLI

Prepare Docker and model access using the [CLI tutorial](../tutorial/01-first-evolution.md), then run these commands from the checkout.

```sh
uv run corsi doctor \
  --experiment local_runs/operator-demo.yaml --components --format json
uv run corsi run \
  --config local_runs/operator-demo.yaml --output local_runs/operator-demo --audit-final
```

| Check | Evidence |
| --- | --- |
| Implementation loaded | Inspect the component checks and `local_runs/operator-demo/input/recipe.yaml` for `PromptLengthLimit` and its configured limit. |
| Filter actually called | In `local_runs/operator-demo/run/archive.jsonl`, find `event.kind: call_result` with `event.call_id: attempt-0:filter`. Open the result referenced by `event.artifacts` relative to `run/`. Check `value.fields.accepted` and `value.fields.reason`. Match the attempt ID to the terminal record. |
| Candidate rejected | Check the `attempt_finished` record and the attempts view. Expect `rejected_filter`, the candidate’s `event.candidate.snapshot_id` and a reason reporting the missing prompt or byte count. Formal Validation for that candidate is skipped. |

To exercise rejection, set `max_bytes` to 1 and use a fresh output directory. If Optimize produces no actual edits, the attempt ends with `no_change` before Filter. Check that the attempt produced a candidate before interpreting the result.

## Adapt the example to another Operator

For a method spanning several stages, see [Add an algorithm](./add-algorithm.md). For an individual stage, identify its return type, failure conditions and allowed side effects. Check decision branches on fixed inputs, then verify the binding, calls and artifacts through the public entry point. For a managed Worker, also check its receipt and metering records. [Operator interfaces](../../../src/corsi/contracts/interfaces.py) · [Evaluation and metering](../explanation/evaluation-and-comparison.md) · [Tests](../../../tests/README.md)

### Register and discover Operators

Use `module/name` to try a local implementation directly. To reuse a short name through the Python API, register it for the stage and set `use: my_select` in that stage of the full Recipe. Remove the explicit `module/name` binding when switching to `use`. The default `config` is an empty mapping.

```python
from corsi.kernel.registry import builtin_registry
from corsi.kernel.recipe import load_recipe

registry = builtin_registry()
for entry in registry.list("select"):
    print(entry.name, entry.module, entry.implementation)

registry.register(
    "select", "my_select", module="my_package.selection", implementation="MySelect"
)
# Both the main interpreter and managed subprocess must be able to import the module.
recipe = load_recipe("recipe.yaml", registry=registry)
```

`OperatorRegistry()` creates an empty registry. `builtin_registry()` returns the bundled entries. Duplicate names within a stage and unknown names raise errors. The CLI resolves bundled names or explicit module/class bindings. The main interpreter and managed subprocesses must be able to import a custom module. If the component runs in a container, include it in the image. The archive stores the resolved implementation and configuration for recovery. [Registry](../../../src/corsi/kernel/registry.py)

## Built-in methods and custom bindings

[GEPA](../../../library/recipes/gepa.yaml), [ACE](../../../library/recipes/ace.yaml), [AHE](../../../library/recipes/ahe.yaml) and [OPRO](../../../library/recipes/opro.yaml) supply default method configurations. Replace the top-level `orchestrator` in a complete Recipe and merge the template’s `loop` fields. Configure Scope, Target, Worker and Benchmark for the task. The four former `*_search.yaml` snippets now use the method names. Native ACE embeds playbook markers in the instruction file.

For JiuwenSwarm editing across attempts, merge the [continuous-session template](../../../library/recipes/continuous_session.yaml) and provide a dedicated session directory and scope ID. For Docker, set `sandbox.profile` to `container`, supply the image and driver path and set `session.model` to a model registered with the broker. Each attempt prepares the product workspace from its current parent and resumes the native session from its checkpoint.

The older ACE configuration bound its stages under `orchestrator.operators` and optimized a separate JSON playbook. To keep that file, allow it in Scope and add the bindings below alongside the other stages. For native ACE, merge the current method template and have the Target load the instruction file containing the playbook.

```yaml
orchestrator:
  use: default
  operators:
    diagnose:
      use: ace_reflection
      config:
        components:
          playbook: [knowledge/playbook.json]
        optimization_object:
          kind: playbook
          paths: [knowledge/playbook.json]
    optimize:
      use: ace_playbook
      config:
        objective: Accumulate reusable strategies
        optimization_object:
          kind: playbook
          paths: [knowledge/playbook.json]
```

In a single-file Experiment, declare the method, parameters and configurable stage bindings under `orchestrator` and adapt resource paths to the Target. GEPA’s evaluation budget is `orchestrator.config.max_metric_calls`. AHE fixes its Gate and allows a Filter override in `orchestrator.operators.filter`. Inspect the prepared Recipe, Lab preview or run report to see the resulting bindings.
