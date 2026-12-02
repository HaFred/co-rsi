# RRSI search

RRSI proposes multiple candidates from one parent and selects a version by measured quality and execution cost.

## When to use RRSI

Use RRSI when your task provides repeatable quality measurements and comparable cost units. The SearchQA example measures Target answering cost in tokens; Worker and critic usage contribute separately to total run usage. A slightly lower-scoring candidate can become the next parent when its cost reduction qualifies within the noise band. This guide covers starting the recipe, selection rules, configuration and reports.

## Start the existing example

Follow the [source installation guide](../how-to/install.md) and prepare Docker, model access and data using the [SearchQA example](../../../examples/searchqa_harness/README.md). Set `OPENAI_BASE_URL`, `OPENAI_API_KEY` and `MODEL_NAME` in the repository root `.env`. Both Target and Worker in this recipe use `MODEL_NAME`.

```sh
uv run corsi agent plan --config examples/searchqa_harness/variants/liteagent-rrsi.yaml
uv run corsi run --config examples/searchqa_harness/variants/liteagent-rrsi.yaml --output ./runs/searchqa-rrsi --audit-final
```

The [recipe](../../../examples/searchqa_harness/variants/liteagent-rrsi.yaml) uses 40 Train, 40 Validation and 100 Test tasks, with two candidates per round and four attempts in total. It edits `prompts/system.md`. Follow progress in the terminal and read `runs/searchqa-rrsi/README.md` after completion.

For a baseline comparison, evaluate the same recipe with `corsi evaluate` in a separate output directory. Keep Test members, initial version and evaluation conditions identical. See the [CLI tutorial](../tutorial/01-first-evolution.md).

## How selection works

Each round fixes one parent and proceeds through four steps:

1. Collect Train feedback and diagnose components to improve.
2. Propose separate candidate changes from the same parent.
3. Check edits, evaluate Validation quality and execution cost, and apply admission rules.
4. Select the eligible candidate with the highest normalized quality score. Break ties by candidate order; retain the parent if none qualifies.

Candidates execute serially, with at most one promotion per round. The edit budget decays across rounds; the existing two-round example allows 4 and then 3 edits per candidate.

### Balance quality and cost

Repeated baseline evaluations estimate a noise band `delta`; a calibrated fixed band can also be configured. The quality floor is the historical best score `S_star` minus `delta`. The baseline and round winners update the historical best.

Use complete, comparable measurements. Normalized quality `S` increases with quality; execution cost `C` must be positive and use the same unit for parent and candidate. After checking the quality floor, apply these rules:

```text
ΔS = S_candidate - S_incumbent
ΔC = (C_candidate - C_incumbent) / C_incumbent
Quality floor: S_candidate >= S_star - delta

ΔS > delta: ΔC <= beta0 + beta1 * ΔS
Otherwise: w_s * ΔS - w_c * ΔC + w_n * novelty > 0
```

Above-band quality gains permit proportional cost growth. Other candidates need positive weighted benefit from quality, cost reduction and verified structural novelty. The example uses a novelty weight of zero.

Suppose the parent and historical best score are 0.800 at 100 tokens per task, with `delta=0.010`. Both candidates pass screening, use comparable measurements and have zero novelty. Gate adds no extra constraints. The quality floor is 0.790.

| Candidate | Validation score / tokens per task | Decision with default weights |
| --- | --- | --- |
| A | 0.820 / 200 | Cost rises by 100%, above the allowed `0.10 + 40 * 0.020 = 0.90`; reject. |
| B | 0.795 / 70 | Above the floor; benefit is `100 * (-0.005) - 15 * (-0.30) = 4.0`; promote. |

B becomes the next parent. The historical best remains 0.800.

## Adjust parameters

Copy the existing recipe before changing it. Parameters below belong to `orchestrator.config`, except `loop.max_attempts`. Check the resolved configuration with `corsi agent plan`. Defaults and validation are defined in the [orchestrator](../../../library/algorithms/rrsi/orchestrator.py).

| Parameters | Defaults or example values | Effect |
| --- | --- | --- |
| `candidates_per_round`, `loop.max_attempts` | 2 candidates; 4 attempts in the example | Attempts must be a positive multiple of candidates per round. |
| `min_edits`, `max_edits` | 1, 4 | Bound the edit budget, which decays across rounds. |
| `noise_band`, `noise_note` | `null`, empty | A nonnegative explicit band and its explanation replace automatic calibration. |
| `calibration_repeats`, `calibration_z` | 3, 2 | Number of baseline evaluations and noise multiplier; automatic calibration requires at least two evaluations. |
| `score_min`, `score_max` | 0, 1 | Normalize quality; bounds must be finite and increasing. |
| `cost_metric` | `tokens` | Select a measured Target cost with a declared unit and minimize direction. |
| `beta0`, `beta1` | 0.10, 40 | Control allowed cost growth above the noise band. |
| `w_s`, `w_c`, `w_n` | 100, 15, 0 | Weight quality, cost reduction and novelty within the band. |
| `components` | Default `prompt: [prompts/**]`; example uses `prompts/system.md` | Map components to editable resources, intersected with Scope. |
| `structural_components` | Empty | Declare components eligible for structural novelty rewards. |
| `stall_window`, `prune_window` | 3, 4 rounds | Detect stalls and suggest pruning components without recent positive gains. |
| `exploration_slots` | 1 | Reserve candidates for unexplored components when stalled; cannot exceed candidates per round. |
| `feedback_scope` | Required: `val_aggregates` | Expose Validation aggregates and committed edit feedback to the Worker. |

`evaluation.repetitions` controls repetitions within one evaluation; `calibration_repeats` controls how many evaluations calibration uses. Train supplies diagnosis, Validation aggregates guide selection, and Test measures the final version. See [evaluation and comparison](evaluation-and-comparison.md) for data isolation rules.

## Read results and resume

Open the run README, or use `uv run corsi report --output ./runs/searchqa-rrsi --format json`. Read `selected_version` first, then the fields under `search`.

| Fields | Meaning |
| --- | --- |
| `incumbent_id`, `incumbent_measurement` | Final parent and its frozen measurement; the ID matches `selected_version`. |
| `best_version`, `best_score` | Highest-scoring version among the baseline and round winners. |
| `algorithm`, `completed_rounds`, `trajectory` | Strategy, committed rounds and score trajectory. |
| `calibration` | Noise band, measurement source and calibration basis. |

In the A/B example, B is `selected_version`, while the earlier version scoring 0.800 is `best_version`. Inspect the round's quality, cost and decision to understand the difference.

Resume with `uv run corsi run --resume --output ./runs/searchqa-rrsi --audit-final`. The framework reuses committed steps and round decisions. See [execution and recovery](execution-and-recovery.md).

To replace stage implementations, follow the [Operator guide](../../zh/how-to/develop-corsi.md) and [Orchestrator guide](../../zh/how-to/develop-corsi.md).

For the method's background, see the [RRSI paper v3](https://arxiv.org/abs/2609.24972v3) and its [upstream implementation](https://github.com/google-research/rrsi).
