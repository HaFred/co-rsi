# SWE-bench Verified：单 Skill 先导配方

[SWE-bench 官方数据指南](https://github.com/SWE-bench/SWE-bench/blob/main/docs/guides/datasets.md)将 Verified 定义为 500 道经人工核查的实例，数据集只有官方 `test` split。[官方 Hugging Face 数据集](https://huggingface.co/datasets/SWE-bench/SWE-bench_Verified)的接入版本固定在提交 `78f471bf655a3137b2e8a75af1501690ec009ec3`；`data/test-00000-of-00001.parquet` 的 SHA-256 为 `030cfd7f2a704c4c0226e7f104c725a3b41230b1d3517f9c915ad7ea5be3fa25`。文件来源及摘要登记在 `adapters/benchmarks/swebench/assets/verified_source.json`。

`benchmark.use: swebench` 搭配 `source: swebench_verified_v1`，沿用已有 Git 工作区准备、可信补丁交接及 SWE-bench 4.1.0 官方评分器。数据准备下载约 6.3 MB 的 Parquet 并校验摘要，选中题目仍需获取固定基础提交；评分需要 Linux、Docker 和 SWE-bench 4.1.0。运行前准备绝对路径的 `CORSI_SWEBENCH_WORKSPACE_ARTIFACTS` 存储目录及[常规环境](README.md#快速开始)。

## 本地 Train/Val/Test 划分

示例 [单 Skill 配方](jiuwenswarm-verified-skill-smoke.yaml)采用 `seed: 42` 与 `counts: {train: 2, val: 1, test: 1}`。不提供 `instances` 时，适配器按 `SHA-256("<seed>:<instance_id>")` 对固定版本的 500 个 ID 排序，再按 Train、Val、Test 顺序取所需数量。生成的 `dataset/manifest.json` 记录实际成员和工作区工件，运行归档保存该身份。选中 ID 必须唯一，且总数不超过 500。

需要人工指定成员时，添加 `instances: {train: [...], val: [...], test: [...]}`；三组列表的长度须分别等于 `counts`，各组 ID 不能重复，未知 ID 会在数据准备时失败。数据源摘要、成员划分、seed、评分器版本和模型设置应一起记录。配方只允许优化 `skills/repository_repair/SKILL.md`。

```sh
uv run corsi doctor --experiment experiments/swebench/jiuwenswarm-verified-skill-smoke.yaml --components
uv run corsi run --config experiments/swebench/jiuwenswarm-verified-skill-smoke.yaml \
  --output local_runs/swebench/verified-skill-smoke --audit-final
```

这里的 Train/Val/Test 是从官方 `test` 数据集中建立的**本地研究划分**，其 Test 分数不是标准 500 题 Verified 榜单分数。要与公开榜单比较，应使用与开发集不重叠的训练来源，并让 Verified 的 500 题全部只作为最终 Test；该配置会准备大量 Git 工作区和 Docker 镜像，需另行规划资源。官方仓库采用 MIT 许可证；Hugging Face 数据卡当前没有单独声明 license 字段，题目涉及的上游仓库各有许可证，发布或再分发时需逐一核对。
