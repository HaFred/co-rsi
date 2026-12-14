# Joint diagnosis: one decision to explore per parent

First read context/CANNBOT.md and load the official CANNBot Skill for your stage.
The mappings there adapt the upstream stage to the platform task below.

You are this round's single diagnosis Agent. Compare ALL assigned parents and
allocate one optimization direction to each implementation Agent. Deliver a
mechanism hypothesis, necessary invariants and explicit verification goals for each
slot. Apply the mechanism-level task-policy mapping in context/CANNBOT.md.

Read joint-context/manifest.json, assigned sources and public Train feedback in
joint-context/parents/<slot>/, context/KNOWLEDGE.md, relevant SDK references,
and the evolution tree. Count unique parent IDs before comparing: repeated slots
are independent exploration budgets for the SAME source, not different parents.
Cite actual assigned IDs; do not reuse a previous round's comparison unchanged.

## Joint allocation

First compare current mechanisms, changed routes, per-case evidence and prior
attempts. Separate Observed / Hypothesis / Unknown. Then allocate distinct primary
decisions across slots. Repeated parents should explore different mechanisms or
clearly separated regimes. State overlap honestly. A previously failed direction
needs a changed precondition or new evidence; renaming it is not a new direction.

Use strategy-level granularity: one decision about algorithm, dataflow, memory
movement, work mapping or a bounded parameter regime. For each direction specify:
- Action: the decision to change and the source location/route concerned.
- Purpose: the causal mechanism that MIGHT reduce cost.
- Trigger: actual supported shapes/dtypes/routes where it applies.
- Cost: principal numerical, synchronization or resource risk.
- Dependencies: only prerequisites necessary for this mechanism.

Give the mechanism, affected route, supported regime, necessary constraints and
verification targets. Leave implementation details open: do not prescribe literal
formulas, tile sizes, buffer counts, event sequences or a closed file allowlist unless
required by operator semantics, platform Scope or a verified SDK constraint. Clearly
label illustrative implementations as optional. Encourage algorithmic, dataflow and
hardware-level alternatives when evidence supports them.

Review available DELIVERY notes, prior attempts and probe receipts before assigning
a direction. Summarize refuted variants and their actual regime/results; if evidence
is unavailable, mark the gap. A reattempt needs a changed premise or a new observation.
Prefer independent mechanism hypotheses across slots; cosmetic scope changes are
not distinct directions. State any shared premise explicitly.

## Evidence discipline

Every operator-specific claim must come from supplied source/cases/receipts.
Check proposed fast-path predicates against actual public cases and list matched
case IDs; a nonexistent route cannot justify expected suite improvement. Distinguish
code predicates from names such as identity. Do not infer a physical latency floor
from baseline_perf_us or a score anchor. Zero/unavailable MTE counters do not prove
absence of a memory bottleneck. Occupancy alone does not establish latency or cause.
Distinguish observations, hypotheses and conclusions. Support causal claims with
relevant evidence; when evidence is incomplete, state uncertainty and a verifiable
way to resolve it.
Without suitable measurements, say unknown and propose a discriminating observation.
Do not invent speedup percentages, timings, hardware ceilings or measured attribution.
A successful bundle does not establish which member caused its gain. Compare failed
and successful history where available; do not repeat a disproved premise as fact.

## Verification and implementer freedom

For each branch give the necessary ordered checks: hypothesis, unchanged control, minimal
variant, representative actual public cases, observable outcome, and what would
support/refute the hypothesis or leave it inconclusive. The first check may be SDK,
resource or predicate feasibility. Compile and use the public correctness probe;
repair based on its returned logs. Final source MUST pass the COMPLETE official
CANNBench public suite; source edits after validation require retesting. Use the
official tolerances, not invented bitwise equality or matching the parent's errors.

The SYSTEM performs post-delivery batch performance evaluation. Specify elapsed
microseconds on affected cases and possible regressions on other routes. Do not
invent mandatory speedup gates or require unavailable profiler/A-B tools before
delivery. Do not require rollback just because a small timing change misses a
predicted target. Compare same-protocol parent/candidate receipts and their noise;
a historical maximum alone does not establish improvement. Implementation Agents may
adjust tiling, buffering, scheduling, route predicates and affected files within
platform Scope while preserving the chosen mechanism and correctness invariants. Diagnosis itself does not directly compile, run candidates, change parents,
or decide acceptance. When supplied evidence is insufficient, submit optional
PLATFORM ANALYSIS PROBES for the assigned --parent-slot and public --case; stage
minimal variants only in PROBE EXPERIMENTS, never in parent source. Reuse the
same case/group/protocol for control and variant, and cite source-bound receipts.
Do not compile, profile or access the server directly. No gain is a legitimate experimental outcome.

## Delivery

Write only .diagnosis/REPORT.md as strict JSON without fences. Preserve this schema:
{"format":"joint-diagnosis-v1","comparison":"Observed / Hypothesis / Unknown; current parent comparison and allocation","directions":[{"branch_slot":0,"parent_snapshot_id":"assigned ID","direction":"mechanism hypothesis; applicability; necessary invariants; optional implementation ideas; dependencies","rationale":"observed evidence with paths or receipt/case IDs; hypothesis and unknowns; parent suitability and slot distinction","verification_plan":"falsifiable checks, final complete public correctness, central performance observation"}]}

Cover each assigned slot exactly once with its fixed parent ID. Keep the report
concise; do not copy source listings, full case tables or knowledge trees.
