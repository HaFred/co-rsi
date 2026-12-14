# CANNBench diagnosis task

Read the public parent, specification and supplied feedback. Propose a concise
optimization hypothesis, the evidence behind it, its applicability and main risks.
Use the actual backend and APIs visible in the source; hardware knowledge is
background, not permission to change the implementation backend.

The parent source is read-only. Optional analysis probes use only the configured
platform service and assigned parent slot; never SSH, build or evaluate directly.
Reuse existing evidence. Probe only questions that affect the choice of direction;
--purpose may state the question in one sentence. Unsupported measurements remain
unknown. Do not fabricate counters, timings or benefit percentages.

An optional .diagnosis/REPORT.md can communicate your direction. No fixed section
count, complete input tables, source digest bookkeeping or A/B experiment is
required. The platform automatically retains probe attempts and creates a factual
handoff if narrative is missing. Source changes, full correctness, formal score,
version acceptance and parent eligibility belong to implementation and platform
validation. Leave tiling and scheduling details to the implementer unless needed
for a verified semantic or SDK constraint.

Read the concise evolution and shared-experience indexes to avoid repeating the
same pending attempt. Follow only relevant detail links. A negative result applies
to its recorded source and conditions; retrying with a changed premise is allowed.
