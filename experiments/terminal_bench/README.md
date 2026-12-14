# Terminal-Bench 2.0 单 Skill TSI

此接入固定 [Terminal-Bench 2.0 任务库](https://github.com/harbor-framework/terminal-bench-2)的来源版本，只优化 `skills/terminal/SKILL.md`。2.0 使用 Harbor 的 `instruction.md`、`task.toml`、容器环境和 `tests/test.sh`；旧版 `task.yaml` / `run-tests.sh` 不适用此适配器。官方验证器在 Agent 结束后才运行，产出 `reward.txt` 或 `reward.json`，见 [Harbor 验证器文档](https://docs.harborframework.com/tasks/verifier)。

## 固定任务清单

在本目录创建 `manifest.json`，并将 `skill-tsi.template.yaml` 复制为实际配方。清单中的 `revision` 必须是所用来源的完整 40 位版本标识；`source_kind` 必须明确为 `upstream-git` 或 `hf-mirror`。`instruction` 必须是该版本的公开 `instruction.md` 原文。旧清单可以不含 `source_kind`，但新实验必须写明来源。`train`、`val`、`test` 是本实验固定的切分，非官方切分。任务 ID 不能跨切分重复，不能把 `tests/` 或 `solution/` 暴露给候选 Agent。

```json
{
  "dataset": "terminal-bench@2.0",
  "source_kind": "hf-mirror",
  "revision": "f2e8c75e23add71613117eecc9498f53bcd7e04e",
  "tasks": [
    {"task_id": "<官方任务目录名>", "split": "train", "instruction": "<instruction.md 原文>"}
  ]
}
```

## 可信 Harbor 桥接协议

`HarborBridgeTarget` 以参数 `[request.json, output_dir]` 启动 `bridge_command` 指定的可信可执行文件，不经 shell。`request.json` 含 `dataset`、`source_kind`、`revision`、`task_id`、`content_id`、`repetition`、`snapshot_id`、`status`、`candidate_dir`、`output_dir`、`timeout`。旧清单的请求不含 `source_kind`。`candidate_dir` 是临时物化的候选快照目录。

`harbor_bridge.py` 是针对 `multi-source-data-merger` 和 HF 镜像版本 `f2e8c75e23add71613117eecc9498f53bcd7e04e` 的单题 smoke 桥接程序，仅能运行该任务。多题单 Skill TSI 需要另配可信桥接，以执行分别固定的 Train、Validation 和 Test 任务。该示例要求候选只有 `skills/terminal/SKILL.md`，核验固定任务文件哈希和镜像标签，调用 Harbor 0.28 的单题 CLI，把 Skill 作为**唯一** `--skill` 注入 Agent。Harbor 0.28 将任务统计写入 job 级 `result.json`，将完整试次写入子目录的 `result.json`。桥接要求唯一试次，并核对任务路径、Agent/Skill 配置、Agent 与验证器的执行顺序，以及原始 reward 与试次结果的一致性，再发布 `trial.json` 和原始 reward。候选快照只读使用，原始 Harbor job 保存在独立 `jobs_dir`。

本机单题验收使用 Harbor 0.28.0、Docker Desktop 的 `linux/amd64` 执行环境和 Terminus 2。CO-RSI 的冻结评估通过桥接注入唯一 Terminal Skill，通过 OpenAI 兼容接口调用配置的模型，原始验证器测试通过 3/3，Harbor reward 与 CO-RSI 的 `resolved` 均为 1。该验证覆盖这一固定任务，完整数据集仍需独立评估。

桥接程序通过环境变量 `CORSI_TB2_BRIDGE_CONFIG` 读取操作员创建的 JSON，例如：

```json
{
  "task_dir": "/absolute/path/to/multi-source-data-merger",
  "jobs_dir": "/absolute/path/to/persistent/corsi-tb2-jobs",
  "harbor_executable": "/absolute/path/to/harbor",
  "agent": "terminus-2",
  "model": "openai/<model-id>"
}
```

桥接配置不包含 API Key；模型凭据由已获授权的执行环境提供。模板中的 `bridge_command` 指向本文件的绝对路径并须具有可执行权限。真实运行先检查 `harbor --version`、`harbor run --help`、Agent 是否支持 Skill，以及可信沙箱是否能拉取预制镜像。不要运行 `docker build`。示例调用：

```bash
export CORSI_TB2_BRIDGE_CONFIG=/absolute/path/to/bridge-config.json
harbor run -p /absolute/path/to/multi-source-data-merger -a oracle -o /absolute/path/to/outputs/oracle --job-name multi-source-data-merger-oracle -n 1 -k 1 -r 0
```

上条是单题 Harbor Oracle 的命令示例。Agent 通过配置好的 CO-RSI 配方调用桥接程序。Oracle 与 Agent 必须使用不同的 job 目录。

桥接程序成功退出前，在 `output_dir` 写入：

- `trial.json`：仅含请求中的身份字段（包括 `source_kind`，如果清单包含此字段），用于绑定任务、候选与版本。
- `reward.txt` **或** `reward.json`：从 Harbor 验证器原样复制的单个 reward 文件。当前 2.0 解决率只接受 0 或 1；JSON 对象形如 `{"reward": 1}`。

Target 核对 `trial.json`、限制文件大小并发布具名工件 `harbor_receipt` 与 `harbor_reward`。Benchmark 通过框架校验摘要后再次核对身份和 reward。桥接程序是可信执行边界：不能由候选资源提供，也不能将模型文本当作验证结果。测试用 mock 桥接程序，无需 Docker；真实 Harbor 验收需要 CLI、受支持沙箱、固定预制镜像和模型凭据。HF 镜像 SHA 不能冒称上游 Git commit。

随附桥接只回传验证器奖励与试次身份，Harbor 内部的模型 token 用量未采集。CO-RSI 若显示 `tokens=0`，该值表示框架未观测到 Target 的模型用量，不应据此比较 token 成本。

`skill-tsi.template.yaml` 是单组件模板，仅允许编辑 Skill 文件。运行前固定任务成员、模型、任务镜像和版本，确认 Train/Validation/Sealed 隔离；请勿把测试集反馈交给优化器。

配置好 `manifest.json`、可信桥接可执行文件及模型服务后，先执行 `corsi doctor --recipe experiments/terminal_bench/skill-tsi.yaml --components` 检查环境，再执行 `corsi run --recipe experiments/terminal_bench/skill-tsi.yaml --output local_runs/terminal-bench-2-skill --audit-final`。
