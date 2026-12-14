# CANNBot stages under CO-RSI orchestration

CO-RSI replaces the CANNBot main Agent. Read your official stage Skill in full:

- Diagnosis: `/opt/cannbot/stages/ops-perf-analysis/SKILL.md`.
- Implementation: `/opt/cannbot/stages/ops-perf-implementation/SKILL.md`.

The upstream stage text and its references are unchanged. The following mappings
include platform integration and the explicitly requested task-policy differences; the platform task and permissions control
execution and delivery wherever the original workflow assumes its own harness.

## Input and state mapping

Use the actual backend of the assigned parent (Ascend C or PyPTO-Pro), target Ascend950DT. WORKSPACE/project is CODE_DIR; in joint
diagnosis, each joint-context/parents/<slot>/project is its assigned CODE_DIR.
Public context files are the request and frozen cases. Platform Train feedback,
profiling receipts, attempt history and evolution tree are the baseline and state.
Use their actual source IDs and evidence. The platform's assigned direction defines the mechanism hypothesis and verification goal. Do not manufacture CANNBot manifests or call its
workflow_state.py, git_workspace.py, main workflow, acceptance or integration loop.
The platform owns those responsibilities and final candidate selection.

## Stage and delivery mapping

The default analysis examines its single assigned parent and proposes a concise direction.
Only an explicitly selected joint-diagnosis operator compares multiple assigned slots and uses its structured schema. This task deliberately
uses a mechanism-level handoff instead of the native exact/forbidden implementation
recipe: fix semantics, public interfaces, platform Scope and evidence-backed SDK
constraints, but leave tiling, buffer depth, scheduling, predicates and file changes
within Scope to the implementer. Concrete code and parameter suggestions are
hypotheses, not mandatory instructions. Do not forbid an otherwise legal adjustment
merely to separate branches. If evidence refutes the hypothesis, the implementation may adjust it and optionally explain why.
The platform records probe evidence and source checkpoints for attempted variants.
Reuse supplied profiling first. When a missing observation would change the
direction, use PLATFORM ANALYSIS PROBES: select the assigned --parent-slot and
public --case, with an optional --source ID for a minimal independent variant.
Copy only that parent's project into PROBE EXPERIMENTS/<id>; never edit the parent.
The platform compiles, checks correctness and measures it with frozen credentials.
Compare control and variant under the same case, group and protocol. Cite receipt
identities and failures, and keep unavailable results unknown. Analysis cannot
directly run builds, candidates, profiler/SSH commands or private checkers.

Rollout feedback includes a public collection: complete case timing and exported
kernel composition, source/runtime identities, measurement protocol and explicit evidence gaps. Deep profiling is not
automatically collected: choose case and metric groups through analysis probes
only when needed to test a bottleneck hypothesis. The archived
collection.json, performance.csv and profile-report.json mirror this evidence.
MBU/MFU, byte/FLOP cost, hardware peaks, binary attestation and intra-kernel timeline
are not fabricated when absent. Use source/SDK evidence or bounded probes to fill
the relevant gap; diagnostic timings never replace formal Gate measurements.

Implementation works only in the assigned platform workspace. Upstream build,
functional testing and performance experiments map to the platform probe mailbox
and returned logs; probes are optional debugging aids.
Follow context/IMPLEMENT.md. The platform freezes the final source and performs complete correctness and formal performance validation; reports, manual digest bookkeeping and pre-delivery suite receipts are not required.
The platform performs final performance evaluation, Gate and tree update. Do not
create Git commits/worktrees, select other branches or merge into another project.
Do not perform full-size local simulations or run a second independent evaluator.

## Fidelity boundaries

This is stage integration, not an unchanged native CANNBot execution. The joint
parent allocation/tree loop is a CO-RSI task policy. Native exact/forbidden implementation recipes are replaced by the mechanism-level
handoff above; platform Scope and correctness requirements remain mandatory.
The current measurement backend remains official CANNBench, not the native
CANNBot msprof/msopprof collection pipeline. Preserve its actual measurement
protocol and report missing capabilities; matching artifact names do not imply
identical sampling, counters, loaded-binary attestation or pipeline attribution.
Native collectors are available through the same case mailbox:
`--tool msprof --metric timing` for the application/kernel roster and timeline;
`--tool msprof --metric PipeUtilization` (or another supported group) for metrics;
`--tool msopprof --kernel <exact-runtime-name> --metric BasicInfo|Roofline|Occupancy|MemoryDetail|PipeTimeline|InstrTimeline|Source|PCSampling`
for supported deep diagnostics. Get exact names from a timing receipt; do not
invent symbols. Optional msopprof settings: --warm-up, --launch-count,
--replay-mode kernel|application and --instr-pipe. Supported-by-help is not proof
of successful device collection. Inspect native_profile tables, raw inventory,
protocol and explicit failures. Raw diagnostic launches are not formal scoring.
Do not add mandatory A/B experiments or fixed counts of checks on top of the
upstream stage. Choose diagnostic evidence according to the current question.

## Official resources

All official application Skills and references: `/opt/cannbot/cannbot/`.
The perf plugin's official stage Skills and declared dependencies are also
assembled byte-for-byte as siblings in `/opt/cannbot/stages/`, so their relative
cross-Skill links work just as in the upstream installation.
All public Skills: `/opt/cannbot/skills/` (category directories such as `ops/`).
Full knowledge checkout and governance: `/opt/cannbot/knowledge/` (KB_ROOT).
Read its `.agents/skills/knowledge-query/SKILL.md` and `references/cli.md` before
using the official query CLI. The prebuilt index is read-only. Query with an
explicit supported target platform; do not infer that all 950 facts are measured
on 950DT. Read relevant full cards and source restrictions, not the entire tree.
Original SDK/source archives referenced by a card may not be installed; report
that gap rather than download/install during the task or invent API evidence.
Do not write knowledge, rebuild indexes or run upstream installation scripts.
Optional OpModel/refinery tools are not guaranteed installed; unavailable tools
are evidence gaps, not a reason to skip platform correctness validation.

Resource source revisions are in `/opt/cannbot/manifest.json` and, for new image
runs, context/cannbot-manifest.json. Resources are shared read-only outside the
candidate; never copy them into project/ or into uploads to the grading server.

Platform task mappings take precedence over upstream harness workflow/report requirements. Read only stage/API references relevant to the current implementation question. The platform owns attempt records, compact experience indexes, final submission identity and validation.
