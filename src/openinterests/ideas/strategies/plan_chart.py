"""THE PLAN'S CHART (usability mandate §2.2): the data `chart.DRAW_JS` draws, built from a
preview plan and the closed bars of the timeframe that produced its entry — pure, never a
fiche (`chart.payload` needs one). The worst allowed entry price is labelled for its side,
the bars stop at the signal close, the A–B–C letters sit where the fiche's chart puts them."""
from __future__ import annotations

from openinterests.market import chart
from openinterests.orders import record
from . import evaluate as ev

#: the entry's timeframe → the chart's name for it, its seconds
TF = {"1h": ("1H", 3600), "4h": ("4H", 14400), "Daily": ("1D", 86400)}
BARS = 90
UNIT = {"1h": "1H", "4h": "4H", "Daily": "Daily"}


def _abc(structure) -> list:
    if not structure:
        return []
    return [{"name": n, "price": float(structure[k]), "time": int(structure[a]) // ev.H4 * ev.H4 // 1000}
            for n, k, a in (("A", "origin", "origin_at"), ("B", "entry", "entry_at"), ("C", "low", "low_at"))]


def named(plan: dict) -> list:
    """A CONFIGURATION'S LEVELS NAMED IN THE CHART (timeframe mandate §2): « B · Daily », « C · Daily » — a short's
    « B′ », « C′ » — on the charts of a shorter unit, never a new label in the price column; its letters stay on its
    own unit. Each with its unit (`timeframe`); none for a plan without a structure on its configuration."""
    cfg, st = plan.get("configuration"), plan.get("structure")
    if not (cfg and st):
        return []
    unit = {"1h": "1H", "4h": "4H", "Daily": "Daily"}.get(cfg.get("timeframe"), "")
    p = "" if plan.get("direction", "long") == "long" else "′"
    return [{"price": float(st[k]), "title": f"{n}{p} · {unit}", "timeframe": cfg["timeframe"], "kind": "configuration"}
            for n, k in (("B", "entry"), ("C", "low"))]


def payload(plan: dict, candles: list, *, coin: str) -> dict:
    """The chart of `plan` on `candles` (any closed bars of its entry timeframe)."""
    tf = plan.get("entry_tf", "4h")
    name, sec = TF[tf]
    close_ms = plan["signal_close_ms"]
    bars = [{"time": k["t"] // 1000, "open": float(k["o"]), "high": float(k["h"]), "low": float(k["l"]),
             "close": float(k["c"])} for k in candles if k["t"] + sec * 1000 <= close_ms][-BARS:]
    long_ = plan.get("direction", "long") == "long"
    #: AT THE ORDER'S PRICE (Playbook preview, 2026-10-28): a limit's, named « Limit »; at once, the worst allowed entry
    order = plan.get("order")
    entry = float(order["price"] if order else plan.get("worst_entry") or plan["buy_limit"])
    cfg = plan.get("configuration")
    return {"coin": coin, "mode": "pre", "bars": bars, "tf": name, "tf_s": sec,
            "stop": float(plan["initial_stop"]), "target": float(plan["target"]["price"]),
            "target_kind": plan["target"]["kind"], "entry": entry,
            "entry_label": "Limit" if order else "Maximum buy price" if long_ else "Minimum sell price", "limit": None,
            "from": bars[-1]["time"] if bars else close_ms // 1000, "dec": chart.price_decimals(entry),
            "levels": [], "keys": [], "abc": [] if cfg else _abc(plan.get("structure")), "named": named(plan),
            "signal": bars[-1]["time"] if bars else None,
            #: THE UNIT AS THE PAGE WRITES IT: « 4H », « 1H », « Daily »
            "title": f"{coin} · {UNIT.get(tf, tf)} · signal candle closed {record.iso(close_ms)[:16].replace('T', ' ')} UTC"}


def from_reading(plan: dict, r: ev.Reading) -> dict:
    """The chart of a preview plan from the reading it was built on."""
    tf = plan.get("entry_tf", "4h")
    src = r.four_hours if tf == "4h" else r.daily if tf == "Daily" else (r.candles or {}).get("1h", [])
    return payload(plan, [] if isinstance(src, str) else src, coin=r.coin)
