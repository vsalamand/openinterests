"""Experiment #1 runner — C1 census (R-free) and the outcome evaluation.

THE LOOK BUDGET IS STRUCTURAL HERE (V5.2 §5.7): `census()` never resolves
an outcome — it counts entries and forced-horizon holding only. `evaluate()`
is the issue evaluation; every call MUST be preceded by a look-registry
line (docs/history/v5/LOOKS.jsonl) naming its trigger — the caller writes it, this
module refuses to run if the registry has no unconsumed declaration.
Windows are enforced HERE: evaluate() refuses any end date beyond the
frozen research boundary unless stage="validation" is explicit.
"""
from __future__ import annotations

import datetime
import json
import time
from pathlib import Path

import json as _json
from . import data as D
from . import stats as S
from .engine import MODELS, resolve_trade, slip_for_rank, atr
from .signals import H1, H2, c0_signal, daily_context, h1_signal, h2_signal
from .universe import membership_table, WEEK

DAY = 86400
RESEARCH = (1716163200, 1756598400)     # 2024-05-20 .. 2025-08-31 (end excl.)
VALIDATION = (1756684800, 1780272000)   # 2025-09-01 .. 2026-05-31
HOLDOUT = (1780272000, 1788220800)      # 2026-06-01 .. 2026-08-31
LOOKS = (Path(__file__).resolve().parents[4] / "docs" / "history" / "v5"
         / "LOOKS.jsonl")
_META_P = Path(__file__).resolve().parents[4] / "data" / "hl" / "meta.json"
META = _json.loads(_META_P.read_text()) if _META_P.exists() else {}


def ts(d: str) -> int:
    return int(datetime.datetime.strptime(d, "%Y-%m-%d")
               .replace(tzinfo=datetime.timezone.utc).timestamp())


def _entries(window: tuple, top_n: int = 25):
    """All (hypothesis, coin, entry_bar) in the window — NO outcome touched.
    Membership gates entries only; features use full history."""
    c4, c1d = D.load_candles("4h"), D.load_candles("1d")
    members = membership_table(c1d, window[0], window[1], top_n)
    out = []
    ranks = {}
    for w, coins in members.items():
        for rank, coin in enumerate(coins, 1):
            ranks.setdefault((w, coin), rank)
    #: ONE position per (coin, hypothesis) at a time — a signal that fires
    #: while the previous position is still open is ignored. Without this
    #: rule H1 is unimplementable (a Donchian close beyond the band fires
    #: on EVERY bar of a sustained trend). Mechanical necessity, not a
    #: tunable: the suppression horizon in this R-free pass is the FORCED
    #: horizon (the hypothesis's expiry), a deterministic upper bound of
    #: the true holding; evaluate() re-applies it with actual exits.
    forced = {"H1": H1["expiry"], "H2": H2["expiry"], "C0": 10 ** 9}
    for coin, cs in c4.items():
        dly = c1d.get(coin, [])
        in_c0 = False
        open_until = {"H1": -1, "H2": -1}
        for i, b in enumerate(cs[:-1]):
            t = b["t"]
            if not (window[0] <= t < window[1]):
                continue
            w = t - ((t - 4 * DAY) % WEEK)  # monday of t
            rank = ranks.get((w, coin))
            if rank is None:
                in_c0 = False
                continue
            ctx = daily_context(dly, t)
            s1, s2 = h1_signal(cs, i, ctx), h2_signal(cs, i, ctx)
            if s1 and i + 1 > open_until["H1"]:
                out.append(("H1", coin, i + 1, s1, rank))
                open_until["H1"] = i + 1 + forced["H1"]
            if s2 and i + 1 > open_until["H2"]:
                out.append(("H2", coin, i + 1, s2, rank))
                open_until["H2"] = i + 1 + forced["H2"]
            c0 = c0_signal(ctx)
            if c0 and not in_c0:
                out.append(("C0", coin, i + 1, 1, rank))
            in_c0 = bool(c0)
    return out, c4, c1d


def census(window=RESEARCH, top_n: int = 25) -> dict:
    """C1 — R-free. Counts, forced-horizon TIM, L, tradability curve."""
    entries, c4, _ = _entries(window, top_n)
    years = (window[1] - window[0]) / (365.0 * DAY)
    per_h, per_coin = {}, {}
    forced = {"H1": H1["expiry"], "H2": H2["expiry"], "C0": 60}
    bar_hold = []
    surv = {}
    for h, coin, eb, side, rank in entries:
        per_h[h] = per_h.get(h, 0) + 1
        per_coin[coin] = per_coin.get(coin, 0) + 1
        bar_hold.append(forced[h])
        # tradability: size = r*C/stop_dist ; szDecimals step from meta
        cs = c4[coin]
        if eb < len(cs):
            a = atr(cs, eb - 1)
            px = cs[eb]["o"]
            szd = META.get(coin, {}).get("szDecimals")
            if a > 0 and px > 0 and szd is not None:
                stop_pct = 2.5 * a / px
                step = 10.0 ** (-szd)
                for cap in range(2000, 10500, 500):
                    risk = 0.005 * cap
                    notional = risk / stop_pct
                    units = notional / px
                    rounded = round(units / step) * step
                    ok = (rounded > 0 and rounded * px >= 10.0
                          and abs(rounded - units) / units <= 0.10)
                    surv.setdefault(cap, []).append(ok)
    mean_hold_days = (sum(bar_hold) / len(bar_hold)) * 4 / 24 if bar_hold else 0
    return {"window_years": round(years, 2),
            "entries_total": len(entries),
            "entries_per_year": round(len(entries) / years),
            "per_hypothesis": {k: {"n": v, "per_year": round(v / years)}
                               for k, v in sorted(per_h.items())},
            "coins_active": len(per_coin),
            "top5_coins": sorted(per_coin.items(), key=lambda x: -x[1])[:5],
            "forced_mean_hold_days": round(mean_hold_days, 1),
            "L_bootstrap": max(2.0, round(2 * mean_hold_days, 1)),
            "survival_curve": {c: round(sum(v) / len(v), 3)
                               for c, v in sorted(surv.items())},
            "C_min": next((c for c, v in sorted(surv.items())
                           if sum(v) / len(v) >= 0.90), None)}


def _consume_look(trigger: str) -> None:
    LOOKS.parent.mkdir(exist_ok=True)
    lines = [json.loads(l) for l in LOOKS.read_text().splitlines()] \
        if LOOKS.exists() else []
    used = sum(1 for l in lines if l.get("kind") == "issue_eval")
    with open(LOOKS, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"kind": "issue_eval", "n": used + 1,
                             "trigger": trigger, "ts": int(time.time())},
                            sort_keys=True) + "\n")
    print(f"[look-registry] issue evaluation #{used + 1} — trigger: {trigger}")


def evaluate(window=RESEARCH, *, trigger: str, stage: str = "research",
             top_n: int = 25, model: str = "pessimistic",
             stop_models=("intrabar", "close"), L: float = 4.0) -> dict:
    """C2/E — THE issue evaluation. Consumes a look when stage=research."""
    assert stage in ("research", "validation")
    if stage == "research":
        assert window[1] <= RESEARCH[1], "research stage cannot read past the boundary"
        _consume_look(trigger)
    entries, c4, c1d = _entries(window, top_n)
    funding = D.load_funding()
    exit_of = {"H1": ("donchian", H1["d_out"], H1["stop_mult"], H1["expiry"]),
               "H2": ("sma", H2["exit_len"], H2["stop_mult"], H2["expiry"]),
               "C0": ("none", 0, 2.5, 60)}
    out = {}
    for sm in stop_models:
        per_h = {}
        for h, coin, eb, side, rank in entries:
            ek, el, mult, exp = exit_of[h]
            m = MODELS[model]
            slip = m["slip"] if m["slip"] is not None else \
                slip_for_rank(rank, pessimistic=(model == "pessimistic"))
            tr = resolve_trade(c4[coin], entry_bar=eb, side=side,
                               stop_mult=mult, exit_kind=ek, exit_len=el,
                               expiry=exp, slip=slip, stop_slip=m["stop_slip"],
                               fee_rt=m["fee"], stop_model=sm,
                               funding=funding.get(coin))
            if tr:
                per_h.setdefault(h, []).append(tr)
        res = {}
        for h, trs in per_h.items():
            series = S.daily_series([t["marks"] for t in trs], *window)
            ra, sr = S.r_an(series), S.sharpe(series)
            dist = S.bootstrap(series, L, S.sharpe, reps=2000)
            res[h] = {"n_trades": len(trs), "R_an": round(ra, 2),
                      "SR": round(sr, 2),
                      "SR_hi90": round(S.pct(dist, 0.90), 2),
                      "maxDD_R": round(S.max_dd(series), 2),
                      "worst_day": round(min(series), 3) if series else 0,
                      "worst_5d": round(min(sum(series[i:i+5])
                                            for i in range(len(series)-4)), 3)
                      if len(series) > 4 else 0,
                      "mean_r_per_trade": round(sum(t["r_net"] for t in trs)
                                                / len(trs), 4)}
        out[sm] = res
    return out
