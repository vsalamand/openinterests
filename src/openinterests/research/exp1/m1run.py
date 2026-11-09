"""EXPERIMENT #3 stage E — traced exploration runner.

STRUCTURAL RULES (frozen protocol + A1):
  - a trial CANNOT run unless its line exists in docs/history/v5/M1-TRIALS.jsonl
    (registered BEFORE the look, with hypothesis and expected sign);
  - trial budget hard cap: 20;
  - witnesses computed on the SAME window/universe/costs: T-BH (always-long
    basket) once, and each trial's own price-only twin;
  - full exploration window only (2024-10-29 .. 2026-05-31), pessimistic
    costs decide, daily-portfolio aggregation, stationary bootstrap;
  - 'beats' (stage-E sense, §4): Calmar_robuste margin > 0.05, tie = no.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from . import stats as S
from .engine import FEE_RT, atr, resolve_hold, resolve_trade, slip_for_rank
from .m1data import SYMBOLS
from . import data as D
from .universe import membership_table, WEEK

DAY = 86400
WINDOW = (1730160000, 1780272000)      # 2024-10-29 .. 2026-05-31
TRIALS = (Path(__file__).resolve().parents[4] / "docs" / "history" / "v5"
          / "M1-TRIALS.jsonl")
MAX_TRIALS = 20


def register_trial(name: str, hypothesis: str, features: str,
                   expected_sign: str, invalidates_if: str) -> int:
    lines = [json.loads(l) for l in TRIALS.read_text().splitlines()] \
        if TRIALS.exists() else []
    assert len(lines) < MAX_TRIALS, "budget d'essais épuisé (20) — E3-K1 ?"
    if any(l["name"] == name for l in lines):
        return next(l["n"] for l in lines if l["name"] == name)
    n = len(lines) + 1
    with open(TRIALS, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"n": n, "name": name, "hypothesis": hypothesis,
                             "features": features, "expected_sign": expected_sign,
                             "invalidates_if": invalidates_if,
                             "ts": int(time.time())}, sort_keys=True,
                            ensure_ascii=False) + "\n")
    print(f"[M1-TRIALS] essai #{n} enregistré: {name}")
    return n


def _registered(name: str) -> bool:
    if not TRIALS.exists():
        return False
    return any(json.loads(l)["name"] == name
               for l in TRIALS.read_text().splitlines())


class Exploration:
    """Loads once; evaluates registered trials on the frozen window."""

    def __init__(self, bars: dict):
        self.bars = {c: [b for b in bs] for c, bs in bars.items()}
        self.funding = D.load_funding()
        c1d = D.load_candles("1d")
        members = membership_table(c1d, WINDOW[0], WINDOW[1])
        self.ranks = {}
        for w, coins in members.items():
            for rank, coin in enumerate(coins, 1):
                self.ranks[(w, coin)] = rank
        self.members = members

    def in_universe(self, coin: str, t: int) -> "int | None":
        w = t - ((t - 4 * DAY) % WEEK)
        return self.ranks.get((w, coin))

    def _resolve(self, coin, eb, side, rank, spec, stop_model):
        cs = self.bars[coin]
        slip = slip_for_rank(rank, pessimistic=True)
        if spec.get("kind") == "hold":
            xb = min(eb + spec["bars"], len(cs) - 1)
            tr = resolve_hold(cs, entry_bar=eb, exit_bar=xb, slip=slip,
                              fee_rt=2 * FEE_RT, funding=self.funding.get(coin))
        else:
            tr = resolve_trade(cs, entry_bar=eb, side=side,
                               stop_mult=spec.get("stop_mult", 2.5),
                               exit_kind=spec.get("exit_kind", "none"),
                               exit_len=spec.get("exit_len", 0),
                               expiry=spec["bars"], slip=slip,
                               stop_slip=2 * 0.0005, fee_rt=2 * FEE_RT,
                               stop_model=stop_model,
                               funding=self.funding.get(coin))
        if tr and side < 0 and spec.get("kind") == "hold":
            tr = dict(tr, marks={d: -r for d, r in tr["marks"].items()},
                      r_net=-tr["r_net"])
        return tr

    def run(self, name: str, signal_fn, spec: dict) -> dict:
        assert _registered(name), f"essai '{name}' NON ENREGISTRÉ — ligne d'abord"
        out = {}
        stop_models = ("intrabar", "close") if spec.get("exit_kind") else ("intrabar",)
        for sm in stop_models:
            marks_all, trades = [], []
            open_until = {}
            for coin, cs in self.bars.items():
                for i in range(60, len(cs) - 1):
                    t = cs[i]["t"]
                    if not (WINDOW[0] <= t < WINDOW[1]):
                        continue
                    rank = self.in_universe(coin, t)
                    if rank is None:
                        continue
                    if i + 1 <= open_until.get(coin, -1):
                        continue
                    side = signal_fn(cs, i)
                    if not side:
                        continue
                    tr = self._resolve(coin, i + 1, side, rank, spec, sm)
                    if tr:
                        marks_all.append(tr["marks"])
                        trades.append(tr["r_net"])
                        open_until[coin] = tr["exit_bar"]
            series = S.daily_series(marks_all, *WINDOW)
            ra, sr = S.r_an(series), S.sharpe(series)
            dd_dist = S.bootstrap(series, 14.0, S.max_dd, reps=1000, path_len=365)
            ddr = max(S.pct(dd_dist, 0.95), S.max_dd(series))
            out[sm] = {"n_trades": len(trades), "R_an": round(ra, 1),
                       "SR": round(sr, 2),
                       "maxDD_robuste": round(ddr, 1),
                       "calmar_robuste": round(ra / ddr, 3) if ddr > 0 else None,
                       "mean_r": round(sum(trades) / len(trades), 3) if trades else 0}
        # le pire des modèles décide (héritage V5.2)
        worst = min(out.values(), key=lambda v: v["R_an"])
        return {"models": out, "decides": worst}
