#!/usr/bin/env python3
"""DID THE COLLECTOR ACTUALLY PRODUCE SOMETHING SINCE THIS RESTART?

Exit 0 = yes, deploy is good. Exit 1 = no, the deploy FAILED.

WHY THIS FILE EXISTS AT ALL. The first version of the deploy's effect
check asked one question — "does `data/hlflow_health.json` exist?" — and
the QA gate blocked its own delivery over it on its very first run:

    « le handler SIGTERM du daemon SORTANT écrit précisément ce fichier
      au moment du restart : le fichier sera toujours présent et récent,
      écrit par l'arrêt de l'ancien processus, et un nouveau daemon qui
      n'écrit rien passe donc ce check à tous les coups »

That is exact. From the second deploy onward the file is always there,
always fresh, written by the process that just DIED. The check built to
catch the half-hour-at-zero-bytes would have hidden it instead.

A PURE FUNCTION, not four lines of shell, because the shell version
could not be tested and this one is the guard on the guard.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def verdict(health: "dict | None", restart_ts: int) -> "tuple[bool, str]":
    """(produced_something, why). Never raises: a checker that crashes is
    a checker that stops answering, and the shell would read that as an
    exit code it did not mean."""
    if health is None:
        return False, "no health record at all — the daemon never signed on"
    if "stopped" in health:
        return False, ("the health record is the OUTGOING daemon's farewell "
                       "note (stopped=SIGTERM) — the new one has written "
                       "nothing")
    at = health.get("at")
    try:
        at = int(at)
    except (TypeError, ValueError):
        return False, f"the health record carries no usable timestamp ({at!r})"
    if at < restart_ts:
        return False, (f"health stamped {at}, BEFORE this restart "
                       f"({restart_ts}) — stale by {restart_ts - at}s")
    return True, f"health stamped {at}, this daemon's own record"


def read_health(path: "Path | None" = None) -> "dict | None":
    p = path or (REPO / "data" / "hlflow_health.json")
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:                        # noqa: BLE001 — absent or corrupt
        return None                          # both mean "no usable record"


def main(argv=None) -> int:
    argv = list(argv if argv is not None else sys.argv[1:])
    # LE MÊME NOM DES DEUX CÔTÉS. `hlflow-install.sh` exporte
    # HLFLOW_RESTART_TS ; ce fichier lisait RESTART_TS. Tant que
    # l'appelant passe l'instant en argument le câblage tient, mais le
    # jour où il ne le passe plus, `restart_ts` vaut 0, `at < restart_ts`
    # ne peut plus jamais être vrai, et le contrôle censé voir « le
    # daemon n'a rien écrit depuis ce redémarrage » repasse au vert sur
    # un fichier de santé vieux de plusieurs jours (constat [Q1]).
    restart_ts = (int(argv[0]) if argv
                  else int(os.environ.get("HLFLOW_RESTART_TS", 0)))
    ok, why = verdict(read_health(), restart_ts)
    print(("OK: " if ok else "!! ") + why)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
