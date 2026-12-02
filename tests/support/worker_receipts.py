# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""A scripted invocation and a complete Worker receipt for contract tests."""


class ReceiptModel:
    def __init__(self, response):
        self.response = response
        self.calls = []

    async def invoke(self, **kwargs):
        self.calls.append(kwargs)
        if isinstance(self.response, Exception):
            raise self.response
        return self.response


def complete_receipt(content):
    return dict(
        output=content,
        error=None,
        records=[dict(operation="ask")],
        agent_usage=dict(complete=True, call_count=1, usage=dict(input_tokens=3, output_tokens=2)),
    )
