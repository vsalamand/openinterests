#!/usr/bin/env python3
"""MAINNET SEEN FROM OUTSIDE: its two sites and its off-site backups, watched from the Testnet machine.

    python scripts/machine/outside_watch.py             # one pass: check, alert on a change, record
    python scripts/machine/outside_watch.py --dry-run   # one pass: say what it sees, send and record nothing

Audit of 2026-12-11 (framing 91-reprise-en-main, lot 5): Mainnet's own signals see a failed unit and a machine that
stops pinging, never a site down as a visitor sees it (Caddy dead, DNS, a TLS certificate expired, a dashboard hung
answering 502), nor a day with no backup kept (GitHub ran backup.yml 29 hours apart from 2026-12-01 to 2026-12-03: no
archive for 2026-12-02, and its check's 30 hours of grace said nothing). This pass runs every five minutes on the
Testnet machine (`openinterests-outside-watch.timer`), off Mainnet's machine, with no account, service or secret of
its own: it sends through Testnet's existing bot (`approval.env`), to the chat its alerts already reach.

WHAT IT CHECKS
- Each site (`SITES`): a GET answered 200 after redirects, its page holding its marker, a certificate that verifies
  and expires in more than `CERT_DAYS` days (Caddy renews 30 days ahead: under 10, renewal is failing).
- The backup run (`BACKUP_STAMP`): the time backup.yml's Testnet leg last kept its archive, written on this machine by
  that leg's last step. What it measures is the run itself (GitHub started it, its Testnet leg went through), not
  Mainnet's archive alone: a Mainnet leg that fails in a run is said at once by backup.yml's own signal (`/fail` to its
  check); this catches the run that never came. A UTC day with no run is said from 02:00 UTC the next day (26 hours
  after that day began): when now >= the start of the last kept day + `BACKUP_DEADLINE_H`. A run that comes back
  before that deadline, the next day, still says the day it skipped, at once (the last day seen is kept in the state:
  a new stamp more than one day after it names the days between). No stamp yet: the watch's first pass stands in.

WHEN IT SPEAKS: a check failing `FAILS_BEFORE_ALERT` passes in a row (ten minutes for a site) is said once; its
recovery is said once. In between, nothing. State: `$OI_ALERT_STATE/outside-watch.json`. A message that cannot leave
leaves the state unchanged (the next pass tries again) and fails the unit: its `OnFailure=` writes the incident.

Exit 0 after a pass, even with a site down (that is a finding, not this unit's failure); 1 when an alert could not be
sent or the state cannot be written; 2 refused (a key in the environment).
"""
from __future__ import annotations

import http.client
import json
import os
import socket
import ssl
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

#: (url, the text its page must hold): both pages' <title> name the product; a proxy's or a host's error page does not
SITES = (("https://openinterests.trade/", "<title>Open Interests"),
         ("https://app.openinterests.trade/", "<title>Open Interests"))
TIMEOUT_S = 15
#: what is read of a page to find its marker (the app's Home is ~110 kB)
READ_BYTES = 1 << 20
CERT_DAYS = 10
BACKUP_STAMP = "backup-kept"
#: a UTC day with no archive kept is said at 02:00 UTC the next day: 26 hours after it began
BACKUP_DEADLINE_H = 50
FAILS_BEFORE_ALERT = 2
STATE = "outside-watch.json"
DAY_S = 86400


def fetch(url: str) -> "tuple[int, str]":
    """(status, the start of the page) of a GET, redirects followed, the certificate verified."""
    req = urllib.request.Request(url, headers={"User-Agent": "openinterests-outside-watch"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_S, context=ssl.create_default_context()) as r:
            return r.status, r.read(READ_BYTES).decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, ""


def cert_expires(host: str) -> float:
    """The epoch at which the certificate `host` serves expires; raises when it does not verify."""
    with socket.create_connection((host, 443), timeout=TIMEOUT_S) as raw:
        with ssl.create_default_context().wrap_socket(raw, server_hostname=host) as s:
            return ssl.cert_time_to_seconds(s.getpeercert()["notAfter"])


def site_problem(url: str, marker: str, now: float, *, get=fetch, expires=cert_expires) -> "str | None":
    """None when the site answers as a visitor expects it; else what is wrong, in a few words."""
    try:
        status, page = get(url)
    except http.client.HTTPException as exc:              # BadStatusLine, IncompleteRead, LineTooLong: not OSErrors
        return f"bad HTTP answer: {exc.__class__.__name__}"
    except (OSError, ValueError) as exc:                  # DNS, refused, timeout, TLS (URLError wraps them)
        reason = getattr(exc, "reason", None) or exc
        if isinstance(reason, ssl.SSLError) or isinstance(exc, ssl.SSLError):
            return f"TLS refused: {reason}"[:200]
        return f"unreachable: {reason}"[:200]
    if status != 200:
        return f"HTTP {status}"
    if marker not in page:
        return "answered 200 without its page"
    try:
        days = (expires(url.split("/")[2]) - now) / DAY_S
    except (OSError, ValueError, KeyError) as exc:
        return f"certificate unreadable: {exc.__class__.__name__}"
    if days < CERT_DAYS:
        return f"certificate expires in {days:.1f} days"
    return None


def day_start(t: float) -> float:
    return t // DAY_S * DAY_S


def day(t: float) -> str:
    return datetime.fromtimestamp(day_start(t), timezone.utc).strftime("%Y-%m-%d")


def stamped(state_dir: Path) -> "float | None":
    """The time backup.yml's Testnet leg last kept its archive, as it wrote it here; None when unread."""
    try:
        return float((state_dir / BACKUP_STAMP).read_text().strip())
    except (OSError, ValueError):
        return None


def backup_problem(state_dir: Path, now: float, since: float) -> "str | None":
    """None while every UTC day before the deadline had its backup run; else the first day without one."""
    kept = stamped(state_dir)
    if kept is None:
        kept, said = since, "no archive recorded on this machine yet"
    else:
        said = "last archive kept " + datetime.fromtimestamp(kept, timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    if now < day_start(kept) + BACKUP_DEADLINE_H * 3600:
        return None
    return f"no archive kept for {day(day_start(kept) + DAY_S)}; {said}"


def skipped(before: "str | None", kept: "float | None") -> list:
    """The UTC days strictly between the last day seen and the day of the stamp now read: the days without a run."""
    if not before or kept is None:
        return []
    first = datetime.strptime(before, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp() + DAY_S
    return [day(t) for t in range(int(first), int(day_start(kept)), DAY_S)]


def checks(state_dir: Path, now: float, since: float, *, get=fetch, expires=cert_expires) -> dict:
    """{name: None when fine, else what is wrong}."""
    out = {url.split("/")[2]: site_problem(url, marker, now, get=get, expires=expires) for url, marker in SITES}
    out["backups"] = backup_problem(state_dir, now, since)
    return out


def message(name: str, problem: "str | None", gap=()) -> str:
    """`problem`: what is wrong (an alert); None: the recovery, naming the days `gap` skipped. The backup's words say
    the run, both machines' legs: its stamp is written by the Testnet leg once its archive is kept."""
    from openinterests.simulation.telegram_text import _b, esc
    if name == "backups":
        if problem:
            return "⚠️ " + _b("Backup late") + esc(f": {problem}. Seen from the Testnet machine.")
        return "✅ " + _b("Backup kept again") + (esc(f": no archive was kept for {', '.join(gap)}.") if gap else "")
    if problem:
        return ("⚠️ " + _b(esc(f"{name} down")) + "\n"
                + esc(f"{problem}, {FAILS_BEFORE_ALERT} checks in a row. Seen from the Testnet machine."))
    return "✅ " + _b(esc(f"{name} back"))


def send_telegram(environ, text: str) -> None:
    from openinterests.execution.l4.telegram_transport import TransportTelegram
    TransportTelegram().send_message(environ["OI_TG_TOKEN_AGENT"], int(environ["OI_TG_CHAT_AGENT"]), text, html=True)


def main(argv=None, environ=None, *, clock=time.time, get=fetch, expires=cert_expires, send=send_telegram) -> int:
    argv = sys.argv[1:] if argv is None else argv
    environ = os.environ if environ is None else environ
    from openinterests.simulation.pilot import PilotRefusal, refuse_keys
    try:
        refuse_keys(dict(environ))
    except (PilotRefusal, ValueError) as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    dry = "--dry-run" in argv
    now = clock()
    state_dir = Path(environ.get("OI_ALERT_STATE") or "/var/lib/openinterests/alerts")
    try:
        state = json.loads((state_dir / STATE).read_text())
    except (OSError, ValueError):
        state = {}
    since = float(state.get("since") or now)
    seen = state.get("checks") or {}
    found = checks(state_dir, now, since, get=get, expires=expires)
    kept = stamped(state_dir)
    failed_send = False
    for name, problem in found.items():
        c = dict(seen.get(name) or {"fails": 0, "alerted": False})
        c["fails"] = c["fails"] + 1 if problem else 0
        text, after = None, {}
        if problem and c["fails"] >= FAILS_BEFORE_ALERT and not c["alerted"]:
            text, after = message(name, problem), {"alerted": True}
        elif name == "backups" and not problem:
            #: THE DAYS A RUN SKIPPED, read when the next stamp comes: named at the recovery when the deadline already
            #: spoke, said at once when the run came back before it (review of 59a158d4)
            gap = skipped(c.get("day"), kept)
            if c["alerted"]:
                text, after = message(name, None, gap), {"alerted": False}
            elif gap:
                back = datetime.fromtimestamp(kept, timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
                text = message(name, f"no archive kept for {', '.join(gap)}; the run came back on {back}")
            if kept is not None:
                after["day"] = day(kept)
        elif not problem and c["alerted"]:
            text, after = message(name, None), {"alerted": False}
        print(f"{name}: {problem or 'ok'}" + (" (said now)" if text else ""), flush=True)
        if text and not dry:
            try:
                missing = [n for n in ("OI_TG_TOKEN_AGENT", "OI_TG_CHAT_AGENT") if not environ.get(n)]
                if missing:
                    raise KeyError(f"missing {missing}")
                send(environ, text)
            except Exception as exc:                    # noqa: BLE001: any failure to leave is the same fact
                print(f"{name}: alert NOT sent ({type(exc).__name__}: {exc})", file=sys.stderr, flush=True)
                failed_send = True
                after = {}                              # nothing recorded: the next pass says it again
        c.update(after)
        seen[name] = c
    if dry:
        return 0
    try:
        state_dir.mkdir(parents=True, exist_ok=True)
        tmp = state_dir / (STATE + ".tmp")
        tmp.write_text(json.dumps({"since": since, "checks": seen}, sort_keys=True) + "\n")
        tmp.replace(state_dir / STATE)
    except OSError as exc:
        print(f"state NOT recorded: {exc}", file=sys.stderr, flush=True)
        return 1
    return 1 if failed_send else 0


if __name__ == "__main__":
    raise SystemExit(main())
