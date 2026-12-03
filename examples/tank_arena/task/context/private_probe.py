"""Client for a role-private platform practice mailbox; no opponent code required."""

import json
import os
from pathlib import Path
import time
import uuid


def practice(source, seed, seat=0, max_ticks=300):
    mailbox = Path(os.environ["CORSI_TANK_PROBE_MAILBOX"])
    identity = uuid.uuid4().hex
    path = mailbox / (identity + ".request.json")
    response = mailbox / (identity + ".response.json")
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(dict(source=source, seed=seed, seat=seat, max_ticks=max_ticks)))
    temporary.replace(path)
    deadline = time.monotonic() + 120
    while not response.exists():
        if time.monotonic() > deadline:
            raise TimeoutError("Private practice response timed out")
        time.sleep(.1)
    value = json.loads(response.read_text())
    if not value.get("complete"):
        raise RuntimeError(value.get("error", "Incomplete private practice"))
    return value
