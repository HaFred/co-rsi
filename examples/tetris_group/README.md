# Six-direction Tetris group optimization

`recipe.yaml` binds the generic group method to the task-owned Tetris evaluator,
six direction files, and wrappers around the original parent planners. Rank is minimized first;
survival ticks are maximized when ranks tie. Failed or rejected proposals retain
their role's parent version.

The plugin uses the existing training runtime with the standard RSI Lab Python
entry point. Build the local wrapper before starting through RSI Lab:

```powershell
docker build --network none -f examples/tetris_group/plugin-runtime.Dockerfile -t corsi-tetris-group:local .
```

The base image `corsi-runtime-base:local` must already contain the Jiuwen
Process CLI backend under `/opt/corsi-backends/jiuwenswarm`, Node.js and PyTorch.
The task layer copies the task code and adds no dependencies or credentials. RSI Lab mounts the selected
checkout read-only and supplies credentials through its existing environment flow.

Select the registered Tetris task and generic group method in RSI Lab. Set the
round count and total wall-clock limit for the intended run; model and credential
values come from the platform's local environment file. The wall-clock limit must cover the selected round count, per-role deadlines and evaluations.


The `corsi-game/1` interface uses `act(observation, actionSpace)` and `{action: ...}`.
Choose `{index: i}` from `actionSpace.actions`. Inspect `python context/probe.py --describe`
and test with `python context/probe.py --output <directory>`. Each role has a fresh private
Worker and readonly own history; training code and weights stay in its owned directory.

Dataset sizes, final Test, independent showcase and token reporting follow the
[shared game contract](../../docs/zh/how-to/games.md). The engine and task assets live
under `examples/artifact_optimization/tasks/tetris_legacy_six`; the directory name records
their origin and is still the current recipe's source.
