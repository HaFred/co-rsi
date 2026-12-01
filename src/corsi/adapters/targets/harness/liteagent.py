# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Execute the LiteAgent Target from a Broker task package."""

from dataclasses import asdict

from corsi.adapters.shared.task_entry import run_event_task
from corsi.substrate.sandbox.service_network import task_service_config


def run_target(options, question, source, working, on_event):
    from corsi.agents.liteagent.runner import LiteAgentAdapter

    output, steps, usage, error = LiteAgentAdapter(
        options["config"],
        max_turns=options["max_turns"],
        timeout=options["timeout"],
        enable_file_tools=options.get("enable_file_tools", False),
        broker_owned=True, on_event=on_event,
        web=task_service_config(),
    ).run_task(source, question, working)
    return dict(output=output, steps=steps, usage=asdict(usage), error=error)


def main():
    run_event_task(run_target)
