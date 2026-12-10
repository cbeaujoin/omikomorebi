#!/usr/bin/env python3
"""Read the voice bench counters from a running daemon (dev tool).

    tools/voice/bench/stats.py [--json]

The daemon only has to load the bench probe (set OMIKOMOREBI_VOICE_BENCH in
its environment); the verb, the aggregation and this printing all live here,
not in Omi. The reply travels over the daemon's normal ctl socket.
"""

from __future__ import annotations

import json
import os
import socket
import sys


def call(payload: dict) -> dict:
    # The daemon's rule: never a shared /tmp (see server.runtime_dir).
    path = os.path.join(
        os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}",
        "omikomorebi.sock",
    )
    client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        client.connect(path)
        client.sendall((json.dumps(payload) + "\n").encode())
        line = client.makefile("r", encoding="utf-8").readline()
    except OSError as error:
        raise SystemExit(f"voice-bench: daemon unreachable ({error})") from error
    finally:
        client.close()
    if not line:
        raise SystemExit("voice-bench: the daemon closed the connection")
    return json.loads(line)


def print_stats(reply: dict) -> int:
    if not reply.get("ok"):
        print("voice-bench: " + str(reply.get("error") or "failed"), file=sys.stderr)
        return 1
    print("engine: " + str(reply.get("tts") or "off"))
    for name, info in sorted((reply.get("providers") or {}).items()):
        state = "ok" if info.get("ok") else "missing"
        detail = str(info.get("detail") or "")
        voices = info.get("voice_count")
        print(
            f"{name:8} {state}"
            + (f"  voices={voices}" if voices else "")
            + (f"  {detail}" if detail else "")
        )
    rss = reply.get("rss") or {}
    daemon_rss = rss.get("daemon")
    if daemon_rss is not None:
        print(f"{'daemon':8} {float(daemon_rss):.1f} MiB")
    for name, info in sorted((rss.get("workers") or {}).items()):
        mib = info.get("mib")
        value = f"{float(mib):.1f} MiB" if mib is not None else "gone"
        print(f"{name:8} {value} (pid {info.get('pid')})")
    stats = reply.get("stats") or {}
    enabled = bool(stats.get("enabled"))
    print(f"{'stats':8} " + ("on" if enabled else "off") + f"  ring={stats.get('ring')}")
    if enabled:
        for name, info in sorted((stats.get("measures") or {}).items()):
            print(
                f"{name:8} n={info.get('samples', 0)}"
                f"  median={float(info.get('median') or 0):.3f}"
                f"  max={float(info.get('max') or 0):.3f}"
            )
        for name, value in sorted((stats.get("counts") or {}).items()):
            print(f"{name:8} {value}")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    reply = call({"cmd": "voice-stats"})
    if "--json" in args:
        print(json.dumps(reply, indent=2))
        return 0 if reply.get("ok") else 1
    return print_stats(reply)


if __name__ == "__main__":
    raise SystemExit(main())
