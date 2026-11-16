#!/usr/bin/env python3
"""MARKETS' COLUMNS TO THE ONE TIMEFRAME (global filters, D1, lot L3): reads the columns kept in `profile.json` and says
what `columns.migrate` changes — each threshold set on another period than the timeframe's removed, never carried over.
Dry by default; `--write` keeps the result with its version, as a page's save would (refused if changed meanwhile).

    OI_MOMENTUM_DIR=/var/lib/openinterests/momentum-breakout python3 scripts/machine/markets_migrate.py [--write]
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))


def main(argv=None) -> int:
    from openinterests.research.momentum_breakout import columns
    argv = sys.argv[1:] if argv is None else argv
    root = Path(os.environ.get("OI_MOMENTUM_DIR", "/var/lib/openinterests/momentum-breakout"))
    from openinterests.research.momentum_breakout import account_files
    with account_files.acting(root):                   # the trader's account's columns (plan A2, lot L2)
        kept = columns.load(root)
        new, said = columns.migrate(kept)
        for line in said or ["nothing to change"]:
            print(line)
        if "--write" in argv and said:
            columns.save(root, dict(new, v=kept.get("v")), at_ms=int(time.time() * 1000))
            print("written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
