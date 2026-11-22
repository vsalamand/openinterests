"""A PLAN AS AN L4 INTENTION — Momentum Breakout Swing in the existing
Telegram approval flow (mandate §7, step 4).

`fiche_for(plan, n, now_ts)` builds the sealed 23-field fiche of the closed
whitelist (`machine/l4/intention.py`), exactly as the pilot does for a
specialist (`paper/derive._fiche_agent`): network `paper`, so the approval
service shows the paper card and keeps its 60-second confirmation; no order
account, no order. The fields carry what the texts need, read back by
`telegram.view`:

- `limit_px` the entry, `quantity` the size, `risk_to_stop` the risk at the
  stop in dollars (1 R), `funded_capital` the reference capital;
- `stop_rule` the stop; `objective` says there is no fixed exit price, the
  +2R price that starts the trailing stop, the instant the signal expires,
  and the plan id (so an interrupted run adopts the proposal it already
  made instead of sending a second card);
- `reason` the name line and the two why bullets;
- `not_after` the signal's expiry, truncated to the second: approving is
  possible until the signal expires, never after.
"""
from __future__ import annotations

import re
from decimal import Decimal

from openinterests.execution.execution import client_id
from openinterests.execution.l4.intention import sealed
from openinterests.simulation.model import intention_id, utc

from openinterests.ideas import facts as why
from openinterests.orders import record as rec
from openinterests.notify import momentum_texts as tg

NETWORK = "paper"
_PLAN_RE = re.compile(r" · plan (\S+)$")


def cloid_for(coin: str, number: int) -> str:
    """Derived exactly as the proposal writer checks it (`Proposer.propose`)."""
    return client_id(tg.STRATEGY_ID, coin, int(number), "open")


def fiche_for(plan: dict, number: int, now_ts: int, *, page_url=None,
              no_order: "str | None" = None) -> dict:
    """`page_url` is the plan's page on the dashboard the card links to,
    when the dashboard address is known."""
    coin = plan["instrument"]
    expires_s = rec.ms(plan["signal_expires_at"]) // 1000
    entry, size = Decimal(plan["entry"]["price"]), Decimal(plan["size_ref"])
    fiche = {
        "account": f"{NETWORK} — no order account, no key",
        "cloid": cloid_for(coin, number), "coin": coin,
        "exposure_after": "none",
        "expected_return": "none planned — no fixed exit price; a trailing stop "
                           "follows the position from +2R",
        "fees": f"reference outcome: {plan['reference_fee']['basis']}, at entry and at exit"
                + ("" if plan["reference_fee"]["confirmed"] else " (not confirmed)"),
        "funded_capital": plan["reference_capital_usd"],
        "funding": "hourly fundingHistory rates × oracle price, recorded",
        "hash": "",
        "intention_id": intention_id(number, now_ts, tg.INTENTION_PREFIX),
        "limit_px": plan["entry"]["price"], "network": NETWORK,
        "not_after": utc(expires_s), "not_before": utc(now_ts),
        "notional_estimate": str(entry * size),
        "objective": (f"no fixed exit price · +2R {plan['activation_2r_price']} starts a "
                      f"trailing stop · valid until {utc(expires_s)}"
                      + _window(plan)
                      + (f" · page {page_url}" if page_url else "")
                      + f" · plan {plan['plan_id']}"),
        #: WHY NO ORDER CAN BE SENT, said on the card (Vincent, 2026-10-02).
        "order_type": f"none — {no_order}" if no_order else f"none — {NETWORK}, no order is sent",
        "quantity": plan["size_ref"],
        "reason": "\n".join([_headline(plan), *[f"• {w}" for w in why.criteria(plan)]]),
        "risk_to_stop": plan["risk_ref_usd"], "side": "buy",
        "stop_rule": f"{plan['initial_stop']} · below the breakout candle's low, never moved",
        "unbounded_residual": f"none — {NETWORK}",
    }
    return sealed(fiche)


def _headline(plan: dict) -> str:
    if plan["score"] is None:
        return f"{tg.NAME} · 4h pivot breakout · rank {plan['rank']}"
    return f"{tg.NAME} · rank {plan['rank']} · score {plan['score']['total']}"


def _window(plan: dict) -> str:
    """Rules v3: the pivot, the maximum price and its basis, for the card."""
    w = plan.get("entry_window")
    if w is None:
        return ""
    t = plan.get("target")
    target = (f" · target {t['price']} ({t['kind']}, {t['level_at'][:10]}) {t['r_from_plan']}R"
              if t else "")
    return (f" · pivot {w['level']} · max {w['max_price']} ({w['max_basis']})"
            f" · plan price at {plan['entry']['at']}{target}")


def plan_id_of(proposee: dict) -> "str | None":
    """The plan a proposal line was made for, or None."""
    found = _PLAN_RE.search(str(proposee.get("objective", "")))
    return found.group(1) if found else None
