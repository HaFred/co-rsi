# 实验配置

[SearchQA Recipe](../../../examples/searchqa_harness/searchqa.yaml)

`agent.target` — 执行候选的角色。

`agent.worker` — 负责诊断或编辑调用的后端。

Benchmark 使用 `benchmark.use` 选择正式名称。SearchQA 在 `benchmark.variant` 选择 `skillopt-hard-f1` 或 `text-em-f1`。数据源、题量、随机种子及切分文件位于 `benchmark.config`。

```yaml
benchmark:
  use: searchqa
  variant: skillopt-hard-f1
  config:
    source: skillopt2000
    counts: {train: 2, val: 1, test: 1}
    seed: 42
```

本地问答输入使用 `config.source: local` 和 `config.splits`。自定义实现用 `module` 和 `name` 替代 `use` 与 `variant`。Recipe 的 `evaluation.benchmark` 使用同样的引用形状。
