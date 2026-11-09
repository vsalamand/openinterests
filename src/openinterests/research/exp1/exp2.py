"""EXPERIMENT #2 — frozen protocol runner (docs/history/EXPERIMENT-2-PROPOSAL.md,
prereg experiment-2-freeze).

Two arms, zero tunables:
  H-R1 : long a coin from the first 4h open after its own daily regime
         (close_1d > SMA50_1d, closed bars only) turns UP, until the first
         4h open after it turns DOWN — or the coin leaves the universe, or
         delists. Continuous holding, NO stop (resolve_hold).
  T-BH : long from the first 4h open after the coin enters the weekly
         top-25 universe, until it leaves it. Membership is its only signal.
Universe exit closes BOTH arms (pre-registered Exp2 symmetry rule).
At window start, a position whose condition already holds opens at the
window's first 4h bar (fees paid there — self-contained window).

Look accounting (E2-0a): ONE call to evaluate2() = ONE look, whatever the
number of arms and fill models inside. Window locks: issue evaluation is
allowed ONLY on RESEARCH2 (stage='research') or HOLDOUT2 (stage='holdout');
any overlap with Exp1's research window is refused.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from . import data as D
from . import stats as S
from .engine import FEE_RT, atr, resolve_hold, slip_for_rank
from .signals import SMA_REGIME
from .universe import membership_table, WEEK

DAY = 86400
RESEARCH1 = (1716163200, 1756598400)     # CONTAMINATED — forbidden
RESEARCH2 = (1756684800, 1780272000)     # 2025-09-01 .. 2026-05-31
HOLDOUT2 = (1780272000, 1788220800)      # 2026-06-01 .. 2026-08-31
LOOKS = (Path(__file__).resolve().parents[4] / "docs" / "history" / "v5"
         / "LOOKS.jsonl")


def _regime_flips(daily: list) -> list:
    """[(t_effective, up: bool)] — regime state changes, effective at the
    daily close (bar t closes at t+DAY). Closed bars only, prefix-safe."""
    out = []
    closes = [r["c"] for r in daily]
    prev = None
    for i in range(SMA_REGIME, len(daily)):
        sma = sum(closes[i - SMA_REGIME:i]) / SMA_REGIME
        up = closes[i] > sma       # wait: needs bar i CLOSED -> effective t
        eff = daily[i]["t"] + DAY
        if prev is None or up != prev:
            out.append((eff, up))
        prev = up
    return out


def _bar_at_or_after(cs: list, t: int) -> "int | None":
    lo, hi = 0, len(cs)
    while lo < hi:
        mid = (lo + hi) // 2
        if cs[mid]["t"] < t:
            lo = mid + 1
        else:
            hi = mid
    return lo if lo < len(cs) else None


def _member_spans(members: dict, coin: str, window: tuple) -> list:
    """[(t_in, t_out)] continuous membership spans within the window,
    from the weekly table (universe exit closes both arms)."""
    spans, cur = [], None
    w0 = window[0] + ((4 * DAY - window[0]) % WEEK)
    w = w0
    while w < window[1]:
        inside = coin in members.get(w, [])
        if inside and cur is None:
            cur = max(w, window[0])
        if not inside and cur is not None:
            spans.append((cur, w))
            cur = None
        w += WEEK
    if cur is not None:
        spans.append((cur, window[1]))
    return spans


def _rank_of(members: dict, coin: str, t: int) -> int:
    w = t - ((t - 4 * DAY) % WEEK)
    lst = members.get(w, [])
    return lst.index(coin) + 1 if coin in lst else 25


def build_spans(window: tuple, arm: str, c4: dict, c1d: dict,
                members: dict) -> list:
    """[(coin, entry_bar, exit_bar, rank)] for one arm. Signal-only: no
    outcome is read here (durations come from regime/membership, not R)."""
    out = []
    for coin, cs in c4.items():
        dly = c1d.get(coin, [])
        for m0, m1 in _member_spans(members, coin, window):
            if arm == "TBH":
                segs = [(m0, m1)]
            else:
                # regime segments inside [m0, m1): state at m0 = last flip
                # before m0 (regime already up -> open at m0, the window is
                # self-contained); then walk the flips inside the span.
                flips = _regime_flips(dly)
                pre = [u for e, u in flips if e <= m0]
                segs, cur = [], (m0 if (pre and pre[-1]) else None)
                for eff, up in flips:
                    if eff <= m0:
                        continue
                    if eff >= m1:
                        break
                    if up and cur is None:
                        cur = eff
                    elif not up and cur is not None:
                        segs.append((cur, eff))
                        cur = None
                if cur is not None:
                    segs.append((cur, m1))
            for s0, s1 in segs:
                eb = _bar_at_or_after(cs, s0)
                xb = _bar_at_or_after(cs, s1)
                if eb is None:
                    continue
                if xb is None:
                    xb = len(cs) - 1
                if xb <= eb:
                    continue
                out.append((coin, eb, xb, _rank_of(members, coin, s0)))
    return out


def census2(window=RESEARCH2) -> dict:
    """E2-C1 — R-free. Spans, exposure, L, C_min curve on H-R1 signals."""
    c4, c1d = D.load_candles("4h"), D.load_candles("1d")
    members = membership_table(c1d, window[0], window[1])
    years = (window[1] - window[0]) / (365.0 * DAY)
    out = {}
    for arm in ("HR1", "TBH"):
        spans = build_spans(window, arm, c4, c1d, members)
        holds = [(xb - eb) * 4 / 24 for _, eb, xb, _ in spans]
        # concurrency by day — one count per (position, day), not per 4h
        # bar (v1 counted bars: 6x inflation, caught at first census read)
        conc = {}
        for coin, eb, xb, _ in spans:
            cs = c4[coin]
            days = {cs[i]["t"] // DAY for i in range(eb, min(xb, len(cs) - 1))}
            for d in days:
                conc[d] = conc.get(d, 0) + 1
        out[arm] = {"positions": len(spans),
                    "entries_per_year": round(len(spans) / years),
                    "mean_hold_days": round(sum(holds) / len(holds), 1) if holds else 0,
                    "median_hold_days": round(sorted(holds)[len(holds)//2], 1) if holds else 0,
                    "concurrency_mean": round(sum(conc.values()) / max(1, len(conc)), 1),
                    "concurrency_max": max(conc.values()) if conc else 0}
    # C_min curve on H-R1 entries (rule frozen: >=90% survive 10% rounding,
    # $10 min notional; provisional r=0.5% re-read with derived r at E2-E)
    meta = json.loads((D.HL.parent / "hl" / "meta.json").read_text()) \
        if (D.HL / "meta.json").exists() else {}
    surv = {}
    for coin, eb, xb, _ in build_spans(window, "HR1", c4, c1d, members):
        cs = c4[coin]
        a = atr(cs, eb - 1)
        px = cs[eb]["o"]
        szd = (meta.get(coin) or {}).get("szDecimals")
        if a <= 0 or px <= 0 or szd is None:
            continue
        stop_pct = 2.5 * a / px
        step = 10.0 ** (-szd)
        for cap in range(1000, 10500, 500):
            notional = 0.005 * cap / stop_pct
            units = notional / px
            rounded = round(units / step) * step
            ok = (rounded > 0 and rounded * px >= 10.0
                  and abs(rounded - units) / units <= 0.10)
            surv.setdefault(cap, []).append(ok)
    out["survival_curve"] = {c: round(sum(v) / len(v), 3)
                            for c, v in sorted(surv.items())}
    out["C_min_provisional_r0.5%"] = next(
        (c for c, v in sorted(surv.items()) if sum(v) / len(v) >= 0.90), None)
    hr1 = out["HR1"]
    out["L_bootstrap"] = max(2.0, round(2 * hr1["mean_hold_days"], 1))
    out["window_years"] = round(years, 2)
    return out


def _one_look(trigger: str) -> None:
    lines = [json.loads(l) for l in LOOKS.read_text().splitlines()] \
        if LOOKS.exists() else []
    used = sum(1 for l in lines if l.get("kind") == "issue_eval_exp2")
    assert used < 2, "budget Exp2 épuisé (2 regards)"
    with open(LOOKS, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"kind": "issue_eval_exp2", "n": used + 1,
                             "trigger": trigger, "ts": int(time.time())},
                            sort_keys=True) + "\n")
    print(f"[look-registry] exp2 issue evaluation #{used + 1} — {trigger}")


def evaluate2(stage: str, *, trigger: str, L: float) -> dict:
    """ONE look, all arms and fill models inside. stage: research|holdout."""
    window = {"research": RESEARCH2, "holdout": HOLDOUT2}[stage]
    assert not (window[0] < RESEARCH1[1] and RESEARCH1[0] < window[1]), \
        "fenêtre contaminée par Exp1 — interdite"
    # funding completeness is a blocking precondition (E2-0c)
    funding = D.load_funding()
    assert len(funding) >= 230, f"funding incomplet: {len(funding)}/233"
    _one_look(trigger)
    c4, c1d = D.load_candles("4h"), D.load_candles("1d")
    members = membership_table(c1d, window[0], window[1])
    fills = {"optimistic": (0.0, FEE_RT), "realistic": (None, FEE_RT),
             "pessimistic": (None, 2 * FEE_RT)}
    out = {}
    for model, (slip0, fee) in fills.items():
        res = {}
        for arm in ("HR1", "TBH"):
            trs = []
            for coin, eb, xb, rank in build_spans(window, arm, c4, c1d, members):
                slip = slip0 if slip0 is not None else \
                    slip_for_rank(rank, pessimistic=(model == "pessimistic"))
                tr = resolve_hold(c4[coin], entry_bar=eb, exit_bar=xb,
                                  slip=slip, fee_rt=fee,
                                  funding=funding.get(coin))
                if tr:
                    trs.append(tr)
            series = S.daily_series([t["marks"] for t in trs], *window)
            ra, sr = S.r_an(series), S.sharpe(series)
            dist = S.bootstrap(series, L, S.sharpe, reps=2000)
            dd_dist = S.bootstrap(series, L, S.max_dd, reps=2000, path_len=365)
            res[arm] = {"n_positions": len(trs), "R_an": round(ra, 2),
                        "SR": round(sr, 2),
                        "SR_hi90": round(S.pct(dist, 0.90), 2),
                        "maxDD_obs": round(S.max_dd(series), 2),
                        "maxDD_q95_365": round(S.pct(dd_dist, 0.95), 2),
                        "worst_day": round(min(series), 3) if series else 0,
                        "mean_r_per_position": round(
                            sum(t["r_net"] for t in trs) / len(trs), 4)
                        if trs else 0}
        out[model] = res
    return out
