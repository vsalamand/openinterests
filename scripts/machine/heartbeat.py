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
- The root filesystem used at `DISK_PCT` or more (incident of 2026-12-21: Mainnet's disk full at 15:29 UTC, said by
  nothing while 90 releases filled it): pings `<url>/fail` naming it, and exits 1 — the unit's own alert
  (`OnFailure=`) records the incident, and on Mainnet says it through its bot. Without a URL (Testnet), it still
  exits 1.

It reads systemd and the root filesystem's usage only; no key, no token, no message of its own.
"""
from __future__ import annotations

import math
import os
import subprocess
import sys
import urllib.request

TIMEOUT_S = 10
#: THE SHARE OF THE ROOT FILESYSTEM USED FROM WHICH IT IS SAID: at today's rates, days before it is full
DISK_PCT = 80


def parse_failed(text: str) -> list:
    """The unit names of `systemctl list-units --state=failed --plain --no-legend` output."""
    return [line.split()[0] for line in text.splitlines() if line.split()]


def failed_units() -> list:
    got = subprocess.run(["systemctl", "list-units", "--state=failed", "--plain", "--no-legend",
                          "--no-pager", "openinterests-*"], capture_output=True, text=True, timeout=20)
    if got.returncode != 0:
        #: SAID, NEVER DROPPED (2026-12-21, 15:34 UTC: two Mainnet units failed, the heartbeat said « 0 failed »)
        print(f"systemd unread (exit {got.returncode}): {(got.stderr or '').strip()[:300]}", file=sys.stderr,
              flush=True)
    return parse_failed(got.stdout)


def disk_used_pct(path: str = "/") -> int:
    """The root filesystem's share used as `df` says it: used over used plus what an unprivileged writer still has
    (root's reserve is not free to the app's user), rounded up."""
    s = os.statvfs(path)
    used = s.f_blocks - s.f_bfree
    total = used + s.f_bavail
    return math.ceil(100 * used / total) if total > 0 else 100


def http_ping(url: str, body: str) -> None:
    req = urllib.request.Request(url, data=body.encode(), method="POST",
                                 headers={"Content-Type": "text/plain"})
    with urllib.request.urlopen(req, timeout=TIMEOUT_S) as r:
        r.read()


def main(environ=None, *, ping=http_ping, failed=failed_units, disk=disk_used_pct) -> int:
    environ = os.environ if environ is None else environ
    url = (environ.get("OI_HEARTBEAT_URL") or "").strip()
    pct = disk()
    full = f"disk / {pct} % used" if pct >= DISK_PCT else ""
    if full:
        #: THE LINE THE UNIT'S ALERT QUOTES (`momentum_unit_alert.last_error` reads an « Error » line first)
        print(f"Error: {full}, said from {DISK_PCT} %", flush=True)
    if not url:
        print("heartbeat disabled: OI_HEARTBEAT_URL absent", flush=True)
        return 1 if full else 0
    if not url.startswith("https://"):
        print("refused: OI_HEARTBEAT_URL must be https", file=sys.stderr)
        return 2
    down = failed() + ([full] if full else [])
    target = url.rstrip("/") + ("/fail" if down else "")
    try:
        ping(target, "\n".join(down))
    except Exception as exc:                            # noqa: BLE001 — any failure to leave is the same fact
        print(f"heartbeat not sent: {type(exc).__name__}", file=sys.stderr)
        return 1
    print(f"heartbeat sent: {len(down) - bool(full)} failed unit(s)" + (f", {full}" if full else ""), flush=True)
    return 1 if full else 0


if __name__ == "__main__":
    raise SystemExit(main())
