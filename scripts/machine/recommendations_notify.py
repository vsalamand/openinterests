"""THE RECOMMENDATIONS' TELEGRAM CARDS, ONE PASS (activation mandate lot 3): run after the
document engine. Sends each new open recommendation once, without any button.

    OI_MOMENTUM_DIR=… OI_TG_TOKEN_AGENT=… OI_TG_CHAT_AGENT=… python scripts/machine/recommendations_notify.py"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.research import recommendations_notify as rn  # noqa: E402

NAMES = ("OI_MOMENTUM_DIR", "OI_TG_TOKEN_AGENT", "OI_TG_CHAT_AGENT")


def main(argv=None, environ=None, **seams) -> int:
    environ = os.environ if environ is None else environ
    missing = [n for n in NAMES if not environ.get(n)]
    if missing:
        print(f"refused: missing {missing}", file=sys.stderr)
        return 2
    #: THE LISTS AND CARDS NOW GO THROUGH MOMENTUM'S VALIDATED PATH, sent by the notifier each
    #: minute (`recommendations_telegram`, Vincent 2026-10-10): nothing is sent from here any more
    print("recommendations: sent by the notifier each minute", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
