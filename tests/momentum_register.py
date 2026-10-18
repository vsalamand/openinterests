"""MOMENTUM'S V6 IN SERVICE AS PRODUCTION'S REGISTER BEGINS (timeframe mandate §5, lot 6): the register's first line,
written « in service before the register » when the register began (2026-10-10). The constant that stood for it is
gone — an empty register, nothing in service —, so a scene that needs Momentum in service writes that line, as
production's register has it."""
from __future__ import annotations

import json
from pathlib import Path

from openinterests.research import activations

AT = "2026-10-10T13:18:04.797Z"


def in_service(root, at: str = AT) -> None:
    """Momentum's v6 activation, the register's first line."""
    from openinterests.research.strategies import document as doc, momentum
    p = Path(root) / activations.PATH
    p.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps({"at": at, "by": "initial", "event": "activate", "sha256": doc.fingerprint(momentum.version(6)),
                       "strategy": momentum.ID, "version": 6, "via": "in service before the register"},
                      sort_keys=True)
    p.write_text(line + "\n" + (p.read_text() if p.exists() else ""))
