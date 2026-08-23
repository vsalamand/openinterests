"""Shared 2.1 context builders — ONE implementation for gate and live.

The gate (analysis/intraday_gate21.py) and the live detection runner
(scripts/intraday_scan.py) must classify days and funding events with the
same code, or the gate lies about what the runner will do — the same
clause that put the managed walk in `replay.py`.
"""
from __future__ import annotations

from openinterests.intraday import session as S


def build_states21(days: dict, include_weekends: bool = False) -> dict:
    """{weekday_session: day_state} with 2.1 context: the regime label
    (router), YESTERDAY'S label (`regime_prior`, causal from 00:00) and
    the sorted taker-delta distribution of the prior 14 calendar days
    (the percentile thresholds F1/F3 read). `days` = {day_epoch:
    [5m candles]}, calendar days included.

    `include_weekends` (2026-08-23, bras week-end T6/T7/T8) : en plus,
    un état par jour de WEEK-END, marqué `weekend: True`. OPT-IN et
    faux par défaut, parce que ce constructeur est partagé avec le
    replay du gate (`analysis/intraday_gate21.py`) : ajouter des jours
    à la population par défaut changerait les chiffres de chaque replay
    historique en silence — la classe « une lecture dérivée rejoue la
    fonction de production » (2026-08-15). Les seuls lecteurs d'un état
    week-end sont les familles de flux (T6/T7/T8), qui ne lisent aucun
    champ de session (audit du 2026-08-23, verbatim au doc de consult) ;
    les percentiles de delta/volume sont calculés sur jours CALENDAIRES
    des deux côtés, donc identiques dans les deux modes. La chaîne
    `regime_prior` des jours de semaine reste STRICTEMENT celle du mode
    par défaut : un état week-end la lit, ne l'alimente jamais."""
    all_keys = sorted(days)
    out = {}
    for i, day in enumerate(all_keys):
        if not S.is_weekday(day):
            if not include_weekends:
                continue
        prior = [days[d] for d in all_keys[max(0, i - 28):i]]
        if len(prior) < 16:
            continue
        st = S.day_state(days[day], day, prior_days=prior)
        st["weekend"] = not S.is_weekday(day)
        deltas = [2 * float(c["tb"]) - float(c.get("v") or 0)
                  for d in prior[-14:] for c in d if c.get("tb") is not None]
        st["delta_sorted"] = sorted(deltas)
        # T4's vol-normalized impulse threshold (2.2 T2/T4 round-1
        # amendment): the 90th percentile of absolute 6-candle moves
        # over the same 14 prior days. Additive — nothing else reads it.
        moves = []
        for d in prior[-14:]:
            for k in range(6, len(d)):
                o = float(d[k - 6]["o"])
                if o:
                    moves.append(abs(float(d[k - 1]["c"]) - o) / o)
        st["move6_p90"] = S.pct_of(sorted(moves), 90) if moves else None
        # Trailing volume and range distributions (2026-08-11, panel
        # consultation on the confluence axes): all four voices named the
        # ABSENCE OF VOLUME as the grid's first defect, and all four
        # proposed the same family — effort versus result, i.e. heavy
        # volume that fails to move price. These two sorted lists are what
        # makes that computable at signal time, causally, from data we
        # already hold. Additive and unscored: the axes are frozen 90 days
        # from 2026-08-09, so this instruments without deciding.
        st["vol_sorted"] = sorted(
            float(c.get("v") or 0) for d in prior[-14:] for c in d)
        st["range_sorted"] = sorted(
            float(c["h"]) - float(c["l"]) for d in prior[-14:] for c in d)
        out[day] = st
    prev = None
    for day in sorted(out):
        out[day]["regime_prior"] = prev
        # Un jour de week-end LIT le dernier régime de semaine mais ne
        # l'alimente jamais : le lundi garde le régime du vendredi comme
        # prior, exactement comme en mode par défaut.
        if not out[day].get("weekend"):
            prev = out[day].get("regime")
    return out


def funding_ctx_for(day: int, funding: list, fund_pct: float) -> dict:
    """{event_ts: {rate, thr}} for the day's 00/08/16 UTC settlements;
    thr = fund_pct percentile of |rate| over the trailing 90 days (needs
    >=60 rows or the event is unjudgeable and stays quiet). `funding` =
    [{"t": epoch_s, "fr": rate}] sorted ascending."""
    out = {}
    for ev in (day, day + 8 * 3600, day + 16 * 3600):
        rate = next((r["fr"] for r in funding if r["t"] == ev), None)
        if rate is None:
            near = [r for r in funding if abs(r["t"] - ev) <= 1800]
            rate = near[0]["fr"] if near else None
        trail = sorted(abs(r["fr"]) for r in funding
                       if ev - 90 * S.DAY_S <= r["t"] < ev)
        thr = S.pct_of(trail, fund_pct) if len(trail) >= 60 else None
        out[ev] = {"rate": rate, "thr": thr}
    return out
