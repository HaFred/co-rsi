# 命令行

`corsi agent plan` · `corsi doctor` · `corsi evaluate` · `corsi run` · `corsi hotfix` · `corsi report`

```sh
corsi evaluate --help
corsi run --help
corsi report --help
```

`corsi hotfix --output RUN --patch PATCH.yaml` 提交下一轮生效的配置修订；省略 `--patch` 查询修订与轮次绑定。见[轮间配置热修复](../how-to/hotfix-run.md)。
