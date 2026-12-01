# Write an Orchestrator and verify recovery

This example implements an orchestrator that selects a parent and ends the attempt. It verifies both the normal outcome and recovery from an interruption within the attempt.

## Locate the change in the default flow

The default orchestrator evaluates the initial version on Validation, runs attempts up to the limit and saves the results. A typical attempt selects a parent, collects Train feedback, diagnoses, edits and filters a candidate, then uses Validation and Gate to decide promotion. The example inherits baseline evaluation, the outer loop and run finalization, and overrides `attempt()`. [Default orchestrator](../../../library/orchestrators/default.py)

## Define the flow and terminal state

1. Call Select to choose a parent.
2. Pass the parent ID to the terminal record.
3. Finish with `no_change` because the attempt created no candidate.

Expect one Select start, one completed call and one terminal record. Attempt 0 skips Rollout. The inherited initial Validation still runs.

## Call Select through the managed runtime

Save this module as `library/orchestrators/my_search.py` in the checkout.

```python
from library.orchestrators.default import DefaultOrchestrator, normalize_config


class Orchestrator(DefaultOrchestrator):
    def attempt(self, runtime, attempt, versions, history):
        choice = runtime.call(
            runtime.operators.select,
            key=f"{attempt}:select",
            stage_input=dict(
                attempt=attempt,
                versions=runtime.versions(versions),
                history=tuple(history),
                ctx=runtime.context(attempt),
            ),
        )
        runtime.finish_attempt(
            attempt, "no_change", "Selection-only check", parent=choice.parent_id
        )


def prepare(config, **requirements):
    return normalize_config(config), {}, False
```

The Recipe binds the strategy behind `runtime.operators.select`. The orchestrator schedules the call with the attempt, eligible versions, history and context. The framework executes and archives it. The first key is `attempt-0:select`. Recovery uses the same key and inputs for the same logical call and checks its bound implementation identity.

`finish_attempt()` saves `choice.parent_id` in the terminal record. The inherited loop reads this outcome and saves it with the run results.

## Register and run

Add `"my_search": "library.orchestrators.my_search"` to `BUILTINS` in `library/orchestrators/__init__.py`. Run `mkdir -p local_runs` at the repository root and copy the [official experiment](../../../examples/searchqa_harness/searchqa.yaml) to `local_runs/select-demo.yaml`. Replace the entire `orchestrator.operators.rollout` node. Update the other fields at the paths shown, keeping the remaining stage bindings.

```yaml
name: searchqa-select-demo
benchmark:
  counts: {train: 2, val: 1, test: 1}
training: null
loop:
  max_attempts: 1
orchestrator:
  use: my_search
  operators:
    rollout:
      use: full_or_random_sampler
```

With epoch training disabled, the new Rollout binding can be assembled for one attempt. The Recipe still binds six stages. The example’s `attempt()` invokes only Select.

Configure model access as described in the [CLI tutorial](../tutorial/01-first-evolution.md) and run the experiment from the checkout.

```sh
uv run corsi run \
  --config local_runs/select-demo.yaml --output local_runs/select-demo
```

## Verify completion and recovery

### Normal completion

Open `local_runs/select-demo/run/archive.jsonl` and inspect each line’s `event`. Find `kind: call_result` with `call_id: attempt-0:select`. For the same attempt, check that `attempt_finished` contains the selected `parent.snapshot_id`, `status: no_change` and reason `Selection-only check`.

Among the `runtime_recorded` events, `metadata.key: attempt-0:select:start:0` should occur once and no key should start with `attempt-0:rollout:start:`. Run `uv run corsi run --resume --output local_runs/select-demo` on the completed directory and check the same terminal state and start count.

### Interrupt after Select commits and before the attempt finishes

Use a fresh directory. Interrupt after `runtime.call()` returns and before `finish_attempt()` commits the terminal state. The archive should already contain the Select start and result. After recovery, look for a `recovery_recorded` event for `attempt-0:select` with `action: reused` and one `no_change` terminal event. The Select start count should still be one.

After registering the module, save the following temporary test as `tests/integration/test_select_only_example.py` in a full checkout. It uses the repository’s offline Recipe with deterministic host-side test components, interrupts execution inside the attempt and resumes from the same directory.

```python
import json

import pytest
import yaml

from corsi.kernel.assembly import create_run, resume_run
from corsi.kernel.recipe import load_recipe
from corsi.orchestration.runtime import OrchestrationRuntime


def test_select_only_recovery(tmp_path, recipe_config, monkeypatch):
    recipe_config["orchestrator"]["use"] = "my_search"
    path = tmp_path / "recipe.yaml"
    path.write_text(yaml.safe_dump(recipe_config), encoding="utf-8")
    recipe = load_recipe(path)
    run_dir = tmp_path / "run"
    archive = run_dir / "archive.jsonl"

    def read_events():
        return [json.loads(line)["event"] for line in archive.read_text().splitlines()]

    def interrupt(*args, **kwargs):
        raise RuntimeError("Interrupt before finishing the round")

    with monkeypatch.context() as patch:
        patch.setattr(OrchestrationRuntime, "finish_attempt", interrupt)
        with pytest.raises(RuntimeError, match="Interrupt before finishing the round"):
            with create_run(recipe, run_dir=run_dir) as run:
                run.run()

    before = read_events()
    assert sum(e["kind"] == "runtime_recorded"
               and e.get("metadata", {}).get("key") == "attempt-0:select:start:0" for e in before) == 1
    assert any(e["kind"] == "call_result" and e.get("call_id") == "attempt-0:select" for e in before)
    assert not any(e["kind"] == "attempt_finished" for e in before)

    with resume_run(run_dir) as run:
        run.run()

    after = read_events()
    starts = [e.get("metadata", {}).get("key", "") for e in after if e["kind"] == "runtime_recorded"]
    assert starts.count("attempt-0:select:start:0") == 1
    assert not any(key.startswith("attempt-0:rollout:start:") for key in starts)
    assert any(e["kind"] == "recovery_recorded" and e.get("call_id") == "attempt-0:select"
               and e.get("action") == "reused" for e in after)
    terminal, = [e for e in after if e["kind"] == "attempt_finished"]
    assert terminal["status"] == "no_change" and terminal["parent"]["snapshot_id"]
```

```sh
uv run --locked pytest tests/integration/test_select_only_example.py
```

Recovery checks call identity before reusing a committed result. Reusing a key with different inputs produces an identity conflict. [Managed runtime](../../../src/corsi/orchestration/runtime.py)

## Extend the stage combination

For each branch, specify its condition, next call, terminal outcome and recovery point. For example, if Filter rejects a candidate, record the candidate and reason and finish with `rejected_filter`. On acceptance, request candidate and parent Validation through the runtime and pass the reports to Gate. Recovery reads the committed Filter decision and follows the same branch. Give each step a stable call key and an observable archive record. [Default flow](../../../library/orchestrators/default.py) · [RRSI](../explanation/rrsi-search.md) · [Execution and recovery](../explanation/execution-and-recovery.md)

To package the stages as a reusable method configuration, see [Add an algorithm](./add-algorithm.md).
