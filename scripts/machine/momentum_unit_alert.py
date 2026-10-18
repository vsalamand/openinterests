#!/usr/bin/env python3
"""THE ALERT WHEN A MOMENTUM UNIT FAILS — systemd `OnFailure=`, without any key.

    python scripts/machine/momentum_unit_alert.py openinterests-momentum-detect.service

Vincent, 2026-10-02: a failed 4h detection retried nothing and told no one
(the 16:00 UTC one, that day): the close was lost silently. Started by
systemd when the unit fails, this says it in Telegram once — which close
issued no plan, the unit's result and its last error line. Since
2026-10-03 the detection retries by itself: this runs only once its
attempts are spent, and every failed attempt is kept by
`momentum_unit_failure_log.py`. It reads systemd and the unit's journal only,
refuses to run next to anything that names a key, and sends one message.
`--dry-run` prints the message instead of sending it (a check on the VPS
without a false alarm). Exit 0 once sent, 2 when refused.

Since 2026-10-15 every production unit names it (`openinterests-alert@.service`):
a unit failing every minute is said ONCE AN HOUR, by a stamp per unit under
`OI_ALERT_STATE`; a stamp it cannot read or write never silences an alert.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.research.machine.l4.telegram_transport import TransportTelegram  # noqa: E402
from openinterests.research.paper.model import local_time  # noqa: E402
from openinterests.research.paper.pilot import PilotRefusal, refuse_keys  # noqa: E402
from openinterests.research.paper.telegram_text import _b, esc  # noqa: E402

NAMES = ("OI_TG_TOKEN_AGENT", "OI_TG_CHAT_AGENT")
DETECT = "openinterests-momentum-detect.service"
ENGINE = "openinterests-strategies-engine.service"
#: where the engine writes its recommendations (the alert unit has no OI_MOMENTUM_DIR of its own)
MOMENTUM_DIR = "/var/lib/openinterests/momentum-breakout"
FOUR_HOURS_S = 4 * 3600
#: THE DETECTION'S ATTEMPTS before it fails (its unit's StartLimitBurst).
ATTEMPTS = 3
_ERROR = re.compile(r"(Error|Exception|Refused|refused|Failed|failed)\b")
#: A UNIT IS SAID AT MOST ONCE PER HOUR (a timer every minute would otherwise say it sixty times)
QUIET_S = 3600


def said_lately(state, unit: str, now: float) -> bool:
    """True when this unit was SAID — sent and taken by Telegram — less than an hour ago. Reads only. No
    state, or a state it cannot read: False — the alert goes out."""
    if not state:
        return False
    try:
        stamp = Path(state) / f"{unit}.said"
        return stamp.is_file() and now - float(stamp.read_text().strip() or 0) < QUIET_S
    except (OSError, ValueError):
        return False


def mark_said(state, unit: str, now: float) -> None:
    """Starts the unit's quiet hour — called only once the message is sent. A stamp it cannot write is
    said on stderr and never fails the alert already sent."""
    if not state:
        return
    try:
        stamp = Path(state) / f"{unit}.said"
        stamp.parent.mkdir(parents=True, exist_ok=True)
        stamp.write_text(f"{now:.0f}\n")
    except OSError as exc:
        print(f"quiet hour not recorded for {unit}: {type(exc).__name__}", file=sys.stderr)


def systemd_show(unit: str) -> dict:
    out = subprocess.run(["systemctl", "show", unit, "--timestamp=unix", "-p", "Result",
                          "-p", "ExecMainStartTimestamp", "-p", "Description"],
                         capture_output=True, text=True, timeout=20).stdout
    return dict(line.split("=", 1) for line in out.splitlines() if "=" in line)


def journal_tail(unit: str) -> list:
    out = subprocess.run(["journalctl", "-u", unit, "-n", "40", "-o", "cat", "--no-pager"],
                         capture_output=True, text=True, timeout=20).stdout
    return out.splitlines()


def last_error(lines: list) -> "str | None":
    """The last line of the unit's own output naming an error — never the
    systemd lines that only say it failed."""
    own = [l.strip() for l in lines if l.strip() and not l.startswith(
        ("openinterests-", "Failed to start", "Starting ", "Finished "))]
    errors = [l for l in own if _ERROR.search(l)]
    found = (errors or own or [None])[-1]
    return None if found is None else found[:240]


def written(root, close_s: int) -> int:
    """The recommendations of this close already written when the pass failed — kept, never rewritten."""
    import json
    from pathlib import Path
    from datetime import datetime, timezone
    at = datetime.fromtimestamp(close_s, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    n = 0
    for p in (Path(root) / "recommendations").glob("*.json"):
        try:
            r = json.loads(p.read_text())
        except (OSError, ValueError):
            continue
        n += isinstance(r, dict) and r.get("schema") == "strategy-recommendation/1" and r.get("close") == at
    return n


def text(unit: str, info: dict, error: "str | None", *, root=MOMENTUM_DIR) -> str:
    started = info.get("ExecMainStartTimestamp", "").lstrip("@")
    result = info.get("Result") or "unknown"
    lines = []
    if unit == ENGINE and started.isdigit():
        #: THE HOUR'S CLOSE (timeframe mandate §4: one hourly timer)
        close = int(started) // 3600 * 3600
        n = written(root, close)
        lines.append("⚠️ " + _b("Strategy engine failed") + esc(f" · close of {local_time(close)} Paris"))
        lines.append(esc(f"{ATTEMPTS} attempts failed · {n} recommendation{'s' if n != 1 else ''} written; "
                         "the rest of this close is not judged."))
        lines.append(esc(f"Last error: {error or 'none read'}"))
        return "\n".join(lines)
    if unit == DETECT and started.isdigit():
        close = int(started) // FOUR_HOURS_S * FOUR_HOURS_S
        lines.append("⚠️ " + _b("Momentum detection failed")
                     + esc(f" · 4h close of {local_time(close)} Paris"))
        lines.append(esc(f"{ATTEMPTS} attempts failed: no plan comes from this close."))
        lines.append(esc(f"Last error: {error or 'none read'} · each failure is logged."))
        return "\n".join(lines)
    name = info.get("Description") or unit
    lines.append("⚠️ " + _b(esc(f"{name} failed")))
    lines.append(esc(f"Result: {result}" + (f" · {error}" if error else "")))
    return "\n".join(lines)


def main(argv=None, environ=None, *, show=systemd_show, journal=journal_tail,
         transport=None, clock=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    environ = os.environ if environ is None else environ
    dry = "--dry-run" in argv
    argv = [a for a in argv if a != "--dry-run"]
    try:
        refuse_keys(dict(environ))
        if len(argv) != 1 or not argv[0].startswith("openinterests-"):
            raise PilotRefusal("one argument: the failed openinterests unit")
        missing = [n for n in NAMES if not environ.get(n)]
        if missing:
            raise PilotRefusal(f"missing {missing}")
        chat = int(environ["OI_TG_CHAT_AGENT"])
    except (PilotRefusal, ValueError) as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    unit = argv[0]
    message = text(unit, show(unit), last_error(journal(unit)), root=environ.get("OI_MOMENTUM_DIR") or MOMENTUM_DIR)
    if dry:
        print(message, flush=True)
        return 0
    state, now = environ.get("OI_ALERT_STATE"), (clock or time.time)()
    if said_lately(state, unit, now):
        print(f"{unit} already said within the hour: nothing sent", flush=True)
        return 0
    (transport or TransportTelegram()).send_message(environ["OI_TG_TOKEN_AGENT"], chat,
                                                    message, html=True)
    #: THE HOUR STARTS ONLY ONCE THE MESSAGE IS OUT: a failed send leaves the next failure free to speak
    mark_said(state, unit, now)
    print(f"alert sent for {unit}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
