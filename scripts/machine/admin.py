#!/usr/bin/env python3
"""THE SPECIALISTS ADMIN — an internal page on 127.0.0.1, read through the tunnel.

    python scripts/machine/admin.py            # serves http://127.0.0.1:8788

Environment (names only): `OI_AGENTS_DIR` (the agent store) and
`OI_PAPER_DIR` (where a demonstration request is dropped). It refuses to
start next to anything that names a key, with ONE exception: the
assistant's API key (mandate MVP 2 T3 §3.9, §12), read by the SDK and
never handed to the sandbox. The admin sends no message and reads no
approval registry.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.research.paper.market import Market  # noqa: E402
from openinterests.research.paper.pilot import PilotRefusal, refuse_keys  # noqa: E402
from openinterests.specialists.admin import Admin, serve  # noqa: E402
from openinterests.specialists.assistant_page import AssistantPages  # noqa: E402

PORT = 8788
#: THE ONE KEY THE ADMIN MAY HOLD: the assistant's, provisioned by Vincent in
#: `/etc/openinterests/assistant.env`. Any other name that looks like a key
#: still stops the admin.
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
    admin.assistant = AssistantPages(admin, market_for=lambda coin: Market(coin=coin))
    print(f"specialists admin: http://127.0.0.1:{PORT}", file=sys.stderr)
    serve(admin, PORT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
