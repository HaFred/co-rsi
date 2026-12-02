# Supported components

Check each recipe for its required dataset, model protocol, runtime image and hardware. SearchQA uses a QA dataset and model endpoint. Paper refinement requires the document build environment. CANNBench uses its designated measurement platform.

Use `resource_guard` in a Recipe to check Scope, required resources, changed Python source, and duplicate candidate contents. A Harness Target binds its resource checks to the Filter. Plain text and code work without a Harness. The AHE Recipe uses `ahe_manifest_filter` to check its change declaration after the shared checks pass. [Operator catalog](operator-catalog.md)
