#!/usr/bin/env python3
"""THE DELAY RECORD OF RULES-v3 RECOMMENDATIONS, and the shared read budget.

    OI_MOMENTUM_DIR=/var/lib/openinterests/momentum-breakout \\
    OI_APPROVAL_DIR=/var/lib/openinterests/approval \\
        python scripts/machine/momentum_delays.py [--day YYYY-MM-DD]

Read-only: prints, as JSON, each rules-v3 plan's steps from the 4h close to
its execution, which plans became impossible to execute, and the heaviest
minute of the shared read budget (on `--day`, by default today, UTC).
Writes nothing, reads no network, refuses next to a key.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.research.machine.l4 import registry  # noqa: E402
from openinterests.research.momentum_breakout import delays, record  # noqa: E402
from openinterests.research.paper.model import parse_utc  # noqa: E402
from openinterests.research.paper.pilot import PilotRefusal, refuse_keys  # noqa: E402


def main(argv=None, environ=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    environ = os.environ if environ is None else environ
    try:
        refuse_keys(dict(environ))
        if not environ.get("OI_MOMENTUM_DIR"):
            raise PilotRefusal("missing ['OI_MOMENTUM_DIR']")
    except PilotRefusal as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    root = Path(environ["OI_MOMENTUM_DIR"])
    day = argv[1] if argv[:1] == ["--day"] and len(argv) > 1 else time.strftime(
        "%Y-%m-%d", time.gmtime())
    cards = {}
    if environ.get("OI_APPROVAL_DIR"):
        for line in registry.read(Path(environ["OI_APPROVAL_DIR"]) / "cartes.jsonl")["lines"]:
            if line.get("at"):
                cards[line["intention_id"]] = parse_utc(line["at"]) * 1000
    rows = []
    for f in record.Store(root).all():
        if f["version"] < record.RULES_V3 or f["signal"] is None:
            continue
        scan_path = root / "scans" / f"scan-{f['scan_id']}.json"
        scan = json.loads(scan_path.read_text()) if scan_path.exists() else None
        ident = (f["approval"] or {}).get("intention_id")
        rows.append(delays.plan_row(f, scan, cards.get(ident)))
    ledger = root / "reads" / f"reads-{day}.jsonl"
    lines = [json.loads(x) for x in ledger.read_text().splitlines()] if ledger.exists() else []
    print(json.dumps({"summary": delays.summary(rows), "plans": rows,
                      "reads": {"day": day, **delays.reads(lines)}}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
