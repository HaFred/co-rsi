from corsi.contracts.benchmark import prepared_benchmark


def prepare_benchmark(benchmark, tasks, *, public=(), private=(), execution=None, grading=None):
    return prepared_benchmark(
        tasks=tasks,
        public_artifacts=list(public),
        private_artifacts=list(private),
        grader_id=benchmark.grader_id,
        runtime_id=benchmark.runtime_id,
        metrics=benchmark.metrics,
        failure_scores=getattr(benchmark, "failure_scores", None),
        execution=execution or {},
        grading=grading or {},
    )


def evaluation_prepared(benchmark, tasks, *, mode="none", no_model=False):
    prepared = prepare_benchmark(benchmark, tasks)
    prepared["conditions"]["grading_metering"] = dict(mode=mode, no_model=no_model)
    return prepared
