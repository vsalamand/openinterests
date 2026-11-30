#!/usr/bin/env python3
"""THE VPS'S EXTERNAL HEARTBEAT — one ping, every five minutes, to a URL outside the VPS.

    python scripts/machine/heartbeat.py

Vincent, 2026-10-15 (minimal operations): an alert sent FROM the VPS cannot say
that the VPS is dead, frozen or cut from the network. A dead-man's switch can:
an external service (healthchecks.io, free plan) expects this ping every five
minutes and mails or messages Vincent when it stops coming.

- `OI_HEARTBEAT_URL` absent (no /etc/openinterests/heartbeat.env yet): the
  heartbeat is DISABLED, says so, pings nothing and exits 0.
- Every production unit healthy: pings the URL.
- A unit `openinterests-*` in the failed state: pings `<url>/fail`, with the
  failed units in the body — the second channel when Telegram is the failure.
- A ping that cannot leave: exit 1, so the unit fails and its own alert speaks.

It reads systemd only; no key, no token, no message of its own.

ITS RESULT KEPT ON THE MACHINE TOO (lot A0, framing `openinterests-reviews/77-trade-like-a-machine/v2/build/D1/KPI.md`,
« Uptime »; Vincent's O45): each run appends `{t, ok, failed_units, every_s}` to `OI_HEALTH_LOG` when set
(`<state>/health.jsonl`), URL or not — `every_s` the timer's period, so that a reader judges availability over the
EXPECTED beats, a missing one never skipped. A line it cannot write is said and never stops the ping.
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

TIMEOUT_S = 10
#: THE TIMER'S PERIOD (`deploy/openinterests-heartbeat.timer`, every 5 minutes)
EVERY_S = 300


def parse_failed(text: str) -> list:
    """The unit names of `systemctl list-units --state=failed --plain --no-legend` output."""
    return [line.split()[0] for line in text.splitlines() if line.split()]


def failed_units() -> list:
    out = subprocess.run(["systemctl", "list-units", "--state=failed", "--plain", "--no-legend",
                          "--no-pager", "openinterests-*"], capture_output=True, text=True, timeout=20).stdout
    return parse_failed(out)


def http_ping(url: str, body: str) -> None:
    req = urllib.request.Request(url, data=body.encode(), method="POST",
                                 headers={"Content-Type": "text/plain"})
    with urllib.request.urlopen(req, timeout=TIMEOUT_S) as r:
        r.read()


def record(environ, down: list, *, clock=time.time) -> None:
    """The run's line in `OI_HEALTH_LOG`, if set — the usage events' append (O_APPEND, fsync); never raises."""
    target = (environ.get("OI_HEALTH_LOG") or "").strip()
    if not target:
        return
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
        from openinterests.account.usage import append
        append(target, [{"t": int(clock() * 1000), "ok": not down, "failed_units": list(down), "every_s": EVERY_S}])
    except Exception as exc:                            # noqa: BLE001 — the ping goes all the same
        print(f"health not recorded: {type(exc).__name__}", file=sys.stderr)


def main(environ=None, *, ping=http_ping, failed=failed_units, clock=time.time) -> int:
    environ = os.environ if environ is None else environ
    url = (environ.get("OI_HEARTBEAT_URL") or "").strip()
    if url and not url.startswith("https://"):
        print("refused: OI_HEARTBEAT_URL must be https", file=sys.stderr)
        return 2
    if not url and not (environ.get("OI_HEALTH_LOG") or "").strip():
        print("heartbeat disabled: OI_HEARTBEAT_URL absent", flush=True)
        return 0
    down = failed()
    if not url:
        record(environ, down, clock=clock)
        print("heartbeat disabled: OI_HEARTBEAT_URL absent", flush=True)
        return 0
    #: THE PING FIRST, ITS LINE AFTER (adversarial review of lot A0): a disk that hangs never holds the external signal
    target = url.rstrip("/") + ("/fail" if down else "")
    try:
        ping(target, "\n".join(down))
    except Exception as exc:                            # noqa: BLE001 — any failure to leave is the same fact
        print(f"heartbeat not sent: {type(exc).__name__}", file=sys.stderr)
        record(environ, down, clock=clock)
        return 1
    print(f"heartbeat sent: {len(down)} failed unit(s)", flush=True)
    record(environ, down, clock=clock)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
