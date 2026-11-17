#!/usr/bin/env python3
"""THE PAGES' READS, UNITS PER MINUTE BY SOURCE (plan A3, lot 4a): a day's ledger of a network's page window read —
median and peak per source and all together (`candles.page_reads`). Read only.

    python3 scripts/machine/page_reads.py <momentum root> <testnet|mainnet> [<day YYYY-MM-DD>, today UTC]
"""
import json
import sys
import time

from openinterests.research.momentum_breakout import candles

if __name__ == "__main__":
    day = sys.argv[3] if len(sys.argv) > 3 else time.strftime("%Y-%m-%d", time.gmtime())
    print(json.dumps(candles.page_reads(sys.argv[1], sys.argv[2], day), indent=1))
