#!/usr/bin/env python3
"""Run the Omikomorebi bridge daemon (systemd service entry point)."""

import signal
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from omikomorebi.server import Daemon  # noqa: E402
from omikomorebi.state import state_path  # noqa: E402


def main() -> int:
    daemon = Daemon(state=state_path())
    daemon.start()

    def stop(*_args) -> None:
        daemon.stop()
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)

    print(f"omikomorebi: listening on {daemon.socket_path}", flush=True)
    backend = daemon.brain.backend
    print(
        "omikomorebi: backend " + (backend.describe() if backend else "none resolved"),
        flush=True,
    )
    while True:
        time.sleep(1)


if __name__ == "__main__":
    raise SystemExit(main())
