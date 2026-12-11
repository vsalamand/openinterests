#!/usr/bin/env python3
"""THE SPECIALISTS ADMIN — an internal page on 127.0.0.1, read through the tunnel.

    python scripts/machine/admin.py            # serves http://127.0.0.1:8788

Environment (names only): `OI_AGENTS_DIR` (the agent store) and
`OI_PAPER_DIR` (where a demonstration request is dropped). It refuses to
start next to anything that names a key, with ONE exception: the former
assistant's API key, tolerated and never read (`ASSISTANT_KEY`). The admin
sends no message and reads no approval registry.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.market.hl_info import Market  # noqa: E402
from openinterests.simulation.pilot import PilotRefusal, refuse_keys  # noqa: E402
from openinterests.specialists.admin import Admin, serve  # noqa: E402

PORT = 8788
#: THE FORMER ASSISTANT'S KEY, TOLERATED, NEVER READ: the assistant left the admin with the specialists' catalogue
#: (framing 91, lot 4; abandoned 2026-09-29), but `/etc/openinterests/admin.env` may still hold its key — Vincent's to
#: remove (keys are his). Tolerated so that the admin still starts meanwhile; any other name that looks like a key
#: still stops it.
ASSISTANT_KEY = "ANTHROPIC_API_KEY"


def main(environ=None) -> int:
    environ = os.environ if environ is None else environ
    try:
        refuse_keys({k: v for k, v in environ.items() if k != ASSISTANT_KEY})
        absents = [n for n in ("OI_AGENTS_DIR", "OI_PAPER_DIR") if not environ.get(n)]
        if absents:
            raise PilotRefusal(f"missing {absents}")
    except PilotRefusal as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    admin = Admin(agents_dir=environ["OI_AGENTS_DIR"], paper_dir=environ["OI_PAPER_DIR"],
                  market=Market())
    print(f"specialists admin: http://127.0.0.1:{PORT}", file=sys.stderr)
    serve(admin, PORT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
