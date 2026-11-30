# CO-RSI

[中文](README.zh.md) | [English](README.md)

CO-RSI is a framework for recursive self-improvement in AI systems, designed to evolve artifacts, agent harnesses, and models together and to compare improvement algorithms under consistent evaluation criteria and cost constraints.

This product serves solely as a workflow orchestration tool and does not embed any AI model capabilities. When users integrate AI models for specific business scenarios, they shall bear full responsibility for compliance obligations under the EU AI Act and other relevant regulatory frameworks.

## Core features

- Compare prompts, tools and runtime settings on the same tasks, or evaluate successive versions of artifacts such as papers and compute kernels.
- Use a recipe to select evaluators, evolution steps and admission policies, and specify which resources candidates can edit.
- Track candidate snapshots, scores and model usage for each run. Resume managed steps after an interruption.

![Evolution framework architecture](docs/en/images/architecture/architecture-overview.svg)

## Documentation

- [Installation](docs/en/how-to/install.md)
- [Evaluate and evolve your first agent](docs/en/tutorial/01-first-evolution.md)
- [Framework architecture](docs/en/explanation/architecture.md)
- [All documentation](docs/README.md)

## Requirements

Windows, macOS and Linux support source installation with Git, uv and Python 3.11–3.13. On Windows, use PowerShell. Sandboxed examples require Docker and a runtime image matching the wheel version and platform.

## Installation

Clone the `develop` branch and install the dependencies. If you already have a checkout, start with `uv sync --locked` in the repository root.

```sh
git clone --branch develop https://github.com/openJiuwen-ai/co-rsi.git
cd co-rsi
uv sync --locked
uv run corsi --help
```

For CLI-only use, install the release wheel with pip in a separate Python environment. [Get and install the wheel](docs/en/how-to/install.md)

## Quick start

Check the bundled MiniAgent resources. A `ready: true` result means the local resources are available.

```sh
uv run corsi agent check --backend miniagent --format json
```

Install the development environment and preview the experiment:

```sh
uv sync --locked
uv run corsi agent plan --config builtin:searchqa/searchqa.yaml
```

Set OPENAI_BASE_URL, OPENAI_API_KEY and MODEL_NAME in a local `.env` file. Start Docker and run:

```sh
uv run corsi evaluate --config builtin:searchqa/searchqa.yaml --output ./runs/searchqa-baseline
```

Open `runs/searchqa-baseline/README.md` for Test completion and scores. Wheel users can run `corsi evaluate` directly.

[Continue through evolution and final comparison](docs/en/tutorial/01-first-evolution.md).

## Related links

- [openJiuwen website](https://www.openjiuwen.com/en/)
- [WorkSwarm website and downloads](https://www.openjiuwen.com/en/workswarm)
- [openJiuwen repositories on GitHub](https://github.com/openJiuwen-ai)
- [openJiuwen repositories on AtomGit](https://gitcode.com/openJiuwen)
- [CO-RSI source repository](https://github.com/openJiuwen-ai/co-rsi)

## License

CO-RSI code is licensed under the [Apache License 2.0](LICENSE). See the [third-party notices](Third_Party_Open_Source_Software_Notice.txt) for bundled materials and their terms.
