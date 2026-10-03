#!/usr/bin/env python3
"""EVERY FAILED ATTEMPT OF A MOMENTUM UNIT, KEPT FOR THE FIX — systemd `ExecStopPost=`.

    python scripts/machine/momentum_unit_failure_log.py openinterests-momentum-detect.service

Vincent, 2026-10-03: a failed detection is retried by itself, and every
failure is logged so that a bug can be corrected. The VPS journal keeps
about five days (200 MB); this file is never rotated. Run by systemd after
EACH attempt of the unit, it does nothing on a success; on a failure it
appends one line to `$OI_MOMENTUM_DIR/failures.jsonl` — the unit, the 4h
close the attempt judged, its number for that close, systemd's result and
exit status, and the attempt's own output with its traceback. It reads
systemd's environment and the attempt's journal only, holds no key, sends
nothing, and never fails the unit: any trouble of its own is printed and
exits 0.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

FOUR_HOURS_S = 4 * 3600
FILE = "failures.jsonl"
KEPT_LINES = 200
#: systemd's own lines about the unit, never part of the traceback.
SYSTEMD = ("openinterests-", "Failed to start", "Starting ", "Finished ")


def attempt_start(unit: str) -> "str | None":
    """When this attempt's main process started (unix seconds), from systemd."""
    out = subprocess.run(["systemctl", "show", unit, "--timestamp=unix", "-p",
                          "ExecMainStartTimestamp", "--value"],
                         capture_output=True, text=True, timeout=20).stdout.strip().lstrip("@")
    return out if out.isdigit() else None


def journal_of(unit: str) -> list:
    """The output of this attempt of the unit, oldest first: the unit's
    journal since the attempt started. Not by invocation id: under
    RestartMode=direct the retried attempts read empty that way (measured on
    the VPS, 2026-10-03)."""
    start = attempt_start(unit)
    if start is None:
        return []
    out = subprocess.run(["journalctl", "-u", unit, "--since", f"@{start}", "-o", "cat",
                          "--no-pager"], capture_output=True, text=True, timeout=20).stdout
    return out.splitlines()


def traceback_of(lines: list) -> list:
    """The last traceback of the attempt, to its final line; [] without one."""
    starts = [i for i, l in enumerate(lines) if l.startswith("Traceback (most recent call last)")]
    if not starts:
        return []
    own = [l for l in lines[starts[-1]:] if not l.startswith(SYSTEMD)]
    return own[:KEPT_LINES]


def entry(unit: str, environ: dict, lines: list, *, now_s: float, earlier: list) -> dict:
    close = int(now_s) // FOUR_HOURS_S * FOUR_HOURS_S
    same = [e for e in earlier if e.get("unit") == unit and e.get("close_s") == close]
    return {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now_s)), "unit": unit,
            "close_s": close, "attempt": len(same) + 1,
            "result": environ.get("SERVICE_RESULT"), "exit_code": environ.get("EXIT_CODE"),
            "exit_status": environ.get("EXIT_STATUS"),
            "invocation": environ.get("INVOCATION_ID"),
            "traceback": traceback_of(lines), "tail": lines[-40:]}


def settled(unit: str, journal, sleep, tries: int = 10) -> list:
    """The attempt's output once journald holds its traceback: it may still be
    writing it when systemd runs this, a few milliseconds after the exit
    (measured on the VPS, 2026-10-03: two attempts of three read empty)."""
    lines = journal(unit)
    for _ in range(tries - 1):
        if traceback_of(lines):
            break
        sleep(0.5)
        lines = journal(unit)
    return lines


def main(argv=None, environ=None, *, journal=journal_of, clock=time.time,
         sleep=time.sleep) -> int:
    argv = sys.argv[1:] if argv is None else argv
    environ = os.environ if environ is None else environ
    try:
        if environ.get("SERVICE_RESULT", "success") == "success":
            return 0
        if len(argv) != 1 or not argv[0].startswith("openinterests-"):
            raise ValueError("one argument: the openinterests unit")
        root = Path(environ["OI_MOMENTUM_DIR"])
        path = root / FILE
        earlier = []
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                try:
                    earlier.append(json.loads(line))
                except ValueError:
                    continue
        lines = settled(argv[0], journal, sleep)
        row = entry(argv[0], environ, lines, now_s=clock(), earlier=earlier)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(f"failure logged: {row['unit']} close {row['close_s']} attempt {row['attempt']}",
              flush=True)
    except Exception as exc:                                    # noqa: BLE001
        #: NEVER THE CAUSE OF A FAILURE: the unit's result is systemd's to say.
        print(f"failure log not written: {type(exc).__name__}: {exc}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
