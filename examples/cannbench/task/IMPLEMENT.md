# CANNBench implementation task

Focus on improving the assigned parent implementation using public feedback and the
concise diagnosis. Preserve semantics, interfaces and the actual backend of the
parent (for example PyPTO-Pro); consult relevant CANNBot/API references when needed.
A diagnosis proposes a hypothesis, not a mandatory literal code recipe.

Edit only the allowed source paths. Do not modify evaluation data, access the
verification host, install dependencies or launch local/private evaluators. Optional
build, correctness and timing probes use the configured platform service only.
Use a short optional --purpose to state the question being tested. You may save a
non-probe attempt with --checkpoint when this service offers it. Neither a purpose,
a report, a coordination JSON note nor an A/B experiment is required for delivery.

The platform records source snapshots, probe parameters and machine results.
Use relevant entries from the shared experience index; follow detail links only
when useful. A previous timeout or failure is evidence about its exact source and
regime, not a universal ban on a direction.

Keep one intended final implementation in the workspace. The platform freezes only
one official submission per flow, performs full correctness and performance checks,
and decides version retention and parent eligibility. Public-suite probes are
optional debugging checks, not an admission requirement. Do not manually maintain
source digests or repeat a suite just because documentation or bytecode changed.
Do not discard a correctness-passing variant solely on a small timing estimate.
If you revert a failed experiment, you may briefly explain why; the platform already
keeps its source and observed results. Reports such as DELIVERY.md are optional.
The platform archives optional delivery notes separately; notes alone do not make
a new source version. An unchanged source uses its parent's validated score and
is explicitly marked no_change, with no invented optimization gain.

When implementation is ready, exit. On a handled timeout or unsuccessful Agent
exit, the platform confirms execution has stopped, prefers a retained fully
validated checkpoint when available, otherwise considers the final source as
unverified. It independently evaluates that selected source; it never treats an
Agent success claim or a probe timeout as a correctness PASS.
