#!/usr/bin/env python3
"""THE DISK SAID BEFORE IT IS FULL — every five minutes, the root filesystem's share used, on each machine.

    python scripts/machine/disk_watch.py

Incident of 2026-12-21: Mainnet's 29 GB root filesystem was full from 15:29 UTC (90 releases never pruned, about 4 GB
a day of deliveries), and nothing said it while it filled. Adversarial review of #1805 (C1, C2): said apart from the
heartbeat, whose own signal (`/fail` for a failed unit, silence for a machine down) stays what it was.

- `HIGH` (80 %) or more, as `df` counts it: said ONCE in Telegram, through the bot of the machine's alert
  (`approval.env`, read by systemd). Back under `LOW` (75 %): said once. In between, nothing: no repeat, no incident
  line, no flapping around one threshold.
- While a deployment holds its lock (`LOCKS`: Mainnet's swap and installer), the disk is not read: a release built
  before the prune is a peak of one swap, never a finding. The kernel's list of locks is read (/proc/locks), never the
  lock taken — taken, even for an instant, it would refuse a swap starting then.
- Its state, `$OI_ALERT_STATE/disk-watch.json`, is written only once a message has left, and only if there is room:
  unwritten, it is said on stderr and nothing breaks (the next pass says it again). A message that cannot leave is said
  on stderr and nothing is recorded: the next pass says it again.

Exit 0 after a pass, whatever it read or could send (a full disk is a finding, not this unit's failure: its alert would
write an incident line every five minutes); 2 refused (a key in the environment).
"""
from __future__ import annotations

import json
import math
import os
import re
import socket
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

HIGH, LOW = 80, 75
STATE = "disk-watch.json"
#: A DEPLOYMENT UNDER WAY ON MAINNET: the swap (deploy/mainnet-swap.sh) and the installer (deploy/mainnet-env.sh, every
#: verb that builds or switches); absent on the Testnet machine
LOCKS = ("/run/oi-mainnet-swap.lock", "/srv/openinterests-mainnet/.deploy.lock")
PROC_LOCKS = "/proc/locks"
_HELD = re.compile(r"\b([0-9a-f]{2,}:[0-9a-f]{2,}):(\d+)\b")


def used_pct(path: str = "/") -> int:
    """The root filesystem's share used as `df` says it: used over used plus what an unprivileged writer still has
    (root's reserve is not free to the app's user, who got ENOSPC first on 2026-12-21), rounded up."""
    s = os.statvfs(path)
    used = s.f_blocks - s.f_bfree
    total = used + s.f_bavail
    return math.ceil(100 * used / total) if total > 0 else 100


def busy(locks=LOCKS, proc_locks=PROC_LOCKS) -> "str | None":
    """The first lock of `locks` some process holds, read from the kernel's list; None when none is (or unread)."""
    try:
        held = {f"{m.group(1)}:{m.group(2)}" for m in _HELD.finditer(Path(proc_locks).read_text())}
    except OSError:
        return None
    for lock in locks:
        try:
            st = os.stat(lock)
        except OSError:
            continue
        if f"{os.major(st.st_dev):02x}:{os.minor(st.st_dev):02x}:{st.st_ino}" in held:
            return lock
    return None


def message(pct: int, high: bool) -> str:
    """No emoji (Vincent, 2026-12-16); pinned in tests/fixtures/disk/telegram/ (tests/test_disk_texts.py)."""
    from openinterests.simulation.telegram_text import _b, esc
    host = socket.gethostname()
    if high:
        return _b(esc(f"Disk {pct}% used")) + esc(f" on {host}. Said again when back under {LOW}%.")
    return _b(esc(f"Disk back to {pct}% used")) + esc(f" on {host}.")


def send_telegram(environ, text: str) -> None:
    from openinterests.execution.l4.telegram_transport import TransportTelegram
    TransportTelegram().send_message(environ["OI_TG_TOKEN_AGENT"], int(environ["OI_TG_CHAT_AGENT"]), text, html=True)


def main(argv=None, environ=None, *, used=used_pct, held=busy, send=send_telegram) -> int:
    environ = os.environ if environ is None else environ
    from openinterests.simulation.pilot import PilotRefusal, refuse_keys
    try:
        refuse_keys(dict(environ))
    except (PilotRefusal, ValueError) as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    lock = held()
    if lock:
        print(f"disk: a deployment holds {lock}: not read this pass", flush=True)
        return 0
    pct = used()
    state_dir = Path(environ.get("OI_ALERT_STATE") or "/var/lib/openinterests/alerts")
    try:
        was_high = json.loads((state_dir / STATE).read_text()).get("high") is True
    except (OSError, ValueError, AttributeError):
        was_high = False
    now_high = pct >= HIGH if not was_high else pct >= LOW
    said = now_high != was_high
    print(f"disk / {pct} % used" + (" (said now)" if said else ""), flush=True)
    if not said:
        return 0
    try:
        missing = [n for n in ("OI_TG_TOKEN_AGENT", "OI_TG_CHAT_AGENT") if not environ.get(n)]
        if missing:
            raise KeyError(f"missing {missing}")
        send(environ, message(pct, now_high))
    except Exception as exc:                            # noqa: BLE001: any failure to leave is the same fact
        print(f"disk: message NOT sent ({type(exc).__name__}: {exc}); the next pass says it again", file=sys.stderr,
              flush=True)
        return 0
    tmp = state_dir / (STATE + ".tmp")
    try:
        state_dir.mkdir(parents=True, exist_ok=True)
        tmp.write_text(json.dumps({"high": now_high, "pct": pct}) + "\n")
        tmp.replace(state_dir / STATE)
    except OSError as exc:
        print(f"disk: state not recorded ({exc}); the next pass says it again", file=sys.stderr, flush=True)
        try:
            tmp.unlink()
        except OSError:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
