"""THE PROFILE A TEST SCENE TRADES UNDER (Vincent, 2026-10-12: the order's risk is read from Profile › Capital and
risk). A scene sets the allocated capital to the reference capital it sizes on, and a max risk that never binds
(100 % of it): the strategy's own share decides, as before the profile — the figures the scenes pinned stay."""
from __future__ import annotations

from openinterests.research.momentum_breakout import profile

#: 2026-09-01T08:00:00Z, the scenes' own date for the capital
AT_MS = 1788249600000


def set_profile(root, allocated, risk=("pct", "100")) -> None:
    profile.write_profile(root, str(allocated), at_ms=AT_MS)
    profile.write_risk(root, *risk, at_ms=AT_MS)


def budgeted(plan: dict) -> dict:
    """A plan read with the profile its scene trades under: the allocated capital at its own reference capital,
    a max that never binds — as the service and the pages attach it (`profile.attach`)."""
    import tempfile
    root = tempfile.mkdtemp()
    set_profile(root, plan["reference_capital_usd"])
    return profile.attach(root, plan)
