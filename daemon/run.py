#!/usr/bin/env python3
"""Run the Omikomorebi bridge daemon (systemd service entry point)."""

import signal
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from omikomorebi.server import Daemon  # noqa: E402
from omikomorebi.setup import wire  # noqa: E402
from omikomorebi.state import state_path  # noqa: E402

# Two looks 5 s apart: a sync or an update that rewrites the folder never
# reads as a removal.
REMOVED_CHECKS = 2
CHECK_EVERY = 5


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
    # `omarchy plugin remove` deletes the folder and stops nothing. The code
    # is already in memory (wire is imported above for this), so notice it,
    # stop the way SIGTERM does (unbind the key, free the mic), drop the
    # links that now dangle, and exit 0: Restart=on-failure leaves it down.
    missing = 0
    while True:
        time.sleep(CHECK_EVERY)
        missing = missing + 1 if wire.plugin_removed() else 0
        if missing >= REMOVED_CHECKS:
            print(f"omikomorebi: {wire.PLUGIN} was removed; stopping", flush=True)
            daemon.stop()
            for path in wire.unwire(only_dead=True):
                print(f"omikomorebi: removed {path}", flush=True)
            return 0


if __name__ == "__main__":
    raise SystemExit(main())
