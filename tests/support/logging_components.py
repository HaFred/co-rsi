# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Real-process log fixtures; credentials are supplied only by test environments."""

import os
import sys
from pathlib import Path

from corsi.kernel.execution.supervisor import RecoverableExecutionError
from tests.support.kernel_runtime import Operators


class LogProducer:
    @staticmethod
    def output(count=1, fail=False):
        from openjiuwen.core.common.logging.manager import LogManager

        logger = LogManager.get_logger("corsi-test-dynamic")
        secret = os.environ.get("TEST_API_KEY", "dummy")
        logger.info("SDK marker %s", secret)
        logger.info('{"nested": {"api_key": "undeclared-test-credential"}}')
        try:
            raise ValueError(secret)
        except ValueError:
            logger.exception("SDK exception marker")
        os.write(1, ("split " + secret[:5]).encode())
        os.write(1, (secret[5:] + "\n").encode())
        sys.stderr.write("stderr marker " + secret + "\n")
        for _ in range(count):
            sys.stdout.write("x" * 4096 + "\n")
        if fail:
            raise ValueError("business failure")
        return "finished"

    @staticmethod
    def multiline():
        secret = os.environ["TEST_PRIVATE_KEY"]
        for chunk in secret:
            os.write(1, chunk.encode())
        os.write(1, b"\nend marker\n")
        return True

    @staticmethod
    def terminate():
        sys.stdout.write("flushed before exit\n")
        sys.stdout.flush()
        os._exit(3)

    @staticmethod
    def oversized():
        os.write(1, b"x" * 200000 + b"\nkept tail\n")
        return True


class RetryOnceOperators(Operators):
    def diagnose(self, parent, rollout, ctx):
        marker = Path(str(self.log) + ".retried")
        if not marker.exists():
            marker.touch()
            self.record("diagnose-failed")
            raise RecoverableExecutionError("temporary logging test failure")
        return super().diagnose(parent, rollout, ctx)
