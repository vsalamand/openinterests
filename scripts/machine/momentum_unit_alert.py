#!/usr/bin/env python3
"""THE INCIDENT WHEN A UNIT FAILS — systemd `OnFailure=`, without any key.

    python scripts/machine/momentum_unit_alert.py openinterests-strategies-engine.service

Vincent, 2026-10-02: a failed 4h detection retried nothing and told no one. Since 2026-10-15 every production unit
names this script (`openinterests-alert@.service`). Since 2026-11-03 (manual trade mandate §0septies.6: « Telegram :
recommandations uniquement sur Testnet ; les erreurs techniques sont détectées, analysées et suivies jusqu'à
résolution »), a failure is no longer sent to Telegram: it is written, each time, to the incident register
`$OI_ALERT_STATE/incidents.jsonl` — its words, its result, its last error and its journal's tail — where it is
analysed and followed to its resolution (`scripts/machine/incidents.py`). It reads systemd and the unit's journal
only and refuses to run next to anything that names a key. `--dry-run` prints the incident instead of recording it.
Exit 0 once recorded, 1 when the register cannot be written (the words then go to the journal), 2 when refused.
"""
from __future__ import annotations

import html
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.simulation.model import local_time  # noqa: E402
from openinterests.execution.l4.telegram_transport import TransportTelegram  # noqa: E402
from openinterests.simulation.pilot import PilotRefusal, refuse_keys  # noqa: E402
from openinterests.simulation.telegram_text import _b, esc  # noqa: E402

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
#: A JOB'S ONE FAILURE IS RECORDED, SAID WHEN IT FAILS AGAIN WITHIN TWO HOURS (Vincent, 2026-12-17: « n'envoie plus les
#: messages inutiles sur mon bot »; seven days of Mainnet's bot: a paper run and a spot trades' pass that failed once and
#: passed at their next run, four messages). A oneshot job without a retry of its own: a broken one fails again at its
#: next run (each minute to each hour), then it is said. A failure that comes back on other days (the midnight paper run
#: of 2026-11-08, twice more by 2026-11-15) is said at its third within RECUR_S. A service, or a job out of its own
#: retries, is said at once.
AGAIN_S = 2 * 3600
RECUR_S, RECUR_N = 7 * 86_400, 2
#: THE REGISTER'S TAIL ONLY: it only grows (457 KB on Mainnet on 2026-12-17, each row its journal's tail), the alert's
#: unit is held to 100M
TAIL_BYTES = 1 << 20


#: A CHECK WHOSE ONE FAILURE IS THE FINDING, SAID AT ONCE (adversarial review, 2026-12-17): the SSH keys compared to
#: their pin — keys changed then put back within five minutes fail one run only
AT_ONCE = ("openinterests-mainnet-ssh-keys.service",)


def said_at_its_second_failure(unit: str, info: dict) -> bool:
    """A oneshot job that systemd does not retry: its first failure waits for a second."""
    return unit not in AT_ONCE and info.get("Type") == "oneshot" and (info.get("Restart") or "no") == "no"


def failed_before(state, unit: str, now: float) -> bool:
    """True when the register holds an earlier failure of this unit within AGAIN_S, or RECUR_N earlier ones within
    RECUR_S. Unread, whatever the reason: True — said, as before."""
    try:
        with (Path(state) / "incidents.jsonl").open("rb") as f:
            f.seek(0, 2)
            size = f.seek(max(0, f.tell() - TAIL_BYTES))
            rows = f.read().decode("utf-8", "replace").splitlines()[1 if size else 0:]
    except Exception:                                   # noqa: BLE001 — a register unread never silences an alert
        return True
    at, days = int(now * 1000), 0
    for line in rows:
        try:
            row = json.loads(line)
            ago = at - int(row.get("at_ms") or 0)
        except (ValueError, TypeError, AttributeError):
            continue
        if row.get("unit") != unit or ago <= 0:
            continue
        if ago <= AGAIN_S * 1000:
            return True
        days += ago <= RECUR_S * 1000
    return days >= RECUR_N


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


#: THE DEPLOYMENT'S NETWORK, as its trader's unit declares it (`OI_NETWORK`): the alert's own unit names none
TRADER_UNIT = "openinterests-momentum-trader.service"


def deployment_network(environ) -> "str | None":
    """`testnet` or `mainnet` — the alert's environment, else the trader's unit; None when neither says it."""
    said = (environ.get("OI_NETWORK") or "").strip().lower()
    if said:
        return said
    try:
        out = subprocess.run(["systemctl", "show", TRADER_UNIT, "-p", "Environment"], capture_output=True,
                             text=True, timeout=20).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    m = re.search(r"\bOI_NETWORK=(\w+)", out)
    return m.group(1).lower() if m else None


def systemd_show(unit: str) -> dict:
    out = subprocess.run(["systemctl", "show", unit, "--timestamp=unix", "-p", "Result",
                          "-p", "ExecMainStartTimestamp", "-p", "Description", "-p", "Type", "-p", "Restart"],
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


def main(argv=None, environ=None, *, show=systemd_show, journal=journal_tail, clock=None, transport=None,
         network_of=deployment_network) -> int:
    argv = sys.argv[1:] if argv is None else argv
    environ = os.environ if environ is None else environ
    dry = "--dry-run" in argv
    argv = [a for a in argv if a != "--dry-run"]
    try:
        refuse_keys(dict(environ))
        if len(argv) != 1 or not argv[0].startswith("openinterests-"):
            raise PilotRefusal("one argument: the failed openinterests unit")
    except (PilotRefusal, ValueError) as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    unit = argv[0]
    info, tail = show(unit), journal(unit)
    error = last_error(tail)
    message = text(unit, info, error, root=environ.get("OI_MOMENTUM_DIR") or MOMENTUM_DIR)
    if dry:
        print(message, flush=True)
        return 0
    #: TELEGRAM CARRIES RECOMMENDATIONS ONLY (Vincent, 2026-11-03, manual trade mandate §0septies.6): a failed unit is
    #: written to the incident register with what its analysis needs, then analysed and followed to its resolution
    #: (`scripts/machine/incidents.py`); never sent. A register it cannot write fails this unit — `systemctl --failed`
    #: shows it to the next analysis — and the incident's words stay in its journal
    now = (clock or time.time)()
    plain = html.unescape(re.sub(r"<[^>]+>", "", message)).replace("⚠️ ", "")
    row = {"at_ms": int(now * 1000), "unit": unit, "name": info.get("Description") or unit,
           "result": info.get("Result") or "unknown", "error": error, "text": plain, "journal": list(tail)[-40:]}
    try:
        state = Path(environ.get("OI_ALERT_STATE") or "")
        if not str(state) or str(state) == ".":
            raise OSError("OI_ALERT_STATE is not set")
        state.mkdir(parents=True, exist_ok=True)
        with (state / "incidents.jsonl").open("a") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    except OSError as exc:
        print(f"incident NOT recorded ({exc}): {plain}", file=sys.stderr, flush=True)
        return 1
    print(f"incident recorded for {unit}", flush=True)
    #: MAINNET'S PERIMETER KEPT (review of 726a5543): beside the register, its alert still goes to Telegram, once an
    #: hour per unit — and when the network cannot be read, as before
    if network_of(environ) == "testnet":
        return 0
    missing = [n for n in ("OI_TG_TOKEN_AGENT", "OI_TG_CHAT_AGENT") if not environ.get(n)]
    if missing:
        print(f"alert not sent: missing {missing}", file=sys.stderr)
        return 0
    if said_at_its_second_failure(unit, info) and not failed_before(state, unit, now):
        print(f"{unit}: its first failure within {AGAIN_S // 3600} h, recorded; said if it fails again", flush=True)
        return 0
    if said_lately(environ.get("OI_ALERT_STATE"), unit, now):
        print(f"{unit} already said within the hour: nothing sent", flush=True)
        return 0
    (transport or TransportTelegram()).send_message(environ["OI_TG_TOKEN_AGENT"], int(environ["OI_TG_CHAT_AGENT"]),
                                                    message, html=True)
    #: THE HOUR STARTS ONLY ONCE THE MESSAGE IS OUT: a failed send leaves the next failure free to speak
    mark_said(environ.get("OI_ALERT_STATE"), unit, now)
    print(f"alert sent for {unit}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
