"""VINCENT'S METRIC: THE BAD TRADES THE ROWS KEPT HIM OUT OF (epic-pre-order-review PO-REQ-64, PO-REQ-65, « Measure »,
« The table read »; coach spine AD-59): per fact shown and in total, from his review sessions ended, their originals
replayed (`coach.replay`) and his real trades (the store's rows, `coach.join`).

- ABANDONED: the original's replay. A bad trade avoided when it replays below zero; R avoided = − Σ the replays below
  zero, R missed = Σ those above, net = − Σ all; « not filled » counts with R zero; « open » (its exit past the candles
  read) waits.
- CHANGED THEN SENT: the whole trade's one net (`rebuild`'s, on its row) minus the original's replayed net, divided by
  the original's 1R — for a trade of a single entry only; a trade of several (an add before or after, or the change
  itself an add) is counted apart, « changed then added », with no R. Two R of different 1R are never subtracted. The
  effect enters the net only (`changed_r` beside): R avoided and R missed are the abandoned tickets'.
- A REPLAY WHOSE FUNDING WAS NOT READ (an hour held, its rate unread): counted apart, `funding_unread`, no R — the real
  trade's net always carries its funding.
- SENT AS THE ORIGINAL: its realised R (the row's) beside the facts shown.
- An original without a stop: dollars only, said as such (`usd`, never in R).
Every figure with its count (INV-5); « avoided » when the net is above zero, « cost » below. Pure."""
from __future__ import annotations

from decimal import Decimal as D

FLAGS = ("red", "amber")
TOTAL = "all"
AVOIDED, COST = "avoided", "cost"


def ended(lines) -> list:
    """EVERY SESSION ENDED of an account's review lines (`preorder.record`'s drawn, held and outcome, in their order):
    `{session, outcome, original: its drawn line, entry: {cloid, at} | None}`, its outcome the record's line (sent,
    changed, abandoned; a session still open has none)."""
    from openinterests.preorder import record
    out = []
    for key, s in record.sessions(lines).items():
        o = s.get("outcome")
        if o is None or s.get("original") is None:
            continue
        out.append({"session": key, "outcome": o.get("outcome"), "original": s["original"], "entry": o.get("entry")})
    return out


def replayed(sessions, candles_of, *, hold_ms: int, rates_of=None) -> list:
    """EACH SESSION WITH ITS ORIGINAL'S REPLAY (`coach.replay`), abandoned or changed: `candles_of(coin, from_ms)` its
    market's 15-minute candles from the original's instant, `rates_of(coin)` its hourly funding (None: not read, said);
    `replay` and `one_r` None for a session sent or an original that cannot be replayed."""
    from openinterests.coach import replay as rp
    out = []
    for s in sessions or ():
        o = rp.from_session(s)
        if o is None:
            out.append(dict(s, replay=None, one_r=None))
            continue
        got = rp.replay(o, candles_of(o.coin, o.at_ms), hold_ms=hold_ms,
                        rates=None if rates_of is None else rates_of(o.coin))
        out.append(dict(s, replay=got, one_r=rp.one_r(o)))
    return out


def effect_samples(measured, rows) -> list:
    """THE REPLAYED ORIGINALS THE EFFECTS COUNT (AD-77, AD-79; `coach.effects.samples`' `replays`): an abandoned one
    filled or not, a changed one in a trade of a single entry, each with its replayed R (None without a stop), the
    facts its original showed, their bands, its horizon and instant."""
    out = []
    for s in measured or ():
        rp = s.get("replay") or {}
        if rp.get("status") not in ("filled", "not filled") or rp.get("funding") is False:
            continue
        if s.get("outcome") == "changed":
            row = _row_of(rows, (s.get("entry") or {}).get("cloid"))
            if row is None or row.get("entries") != 1:
                continue
        elif s.get("outcome") != "abandoned":
            continue
        original = s.get("original") or {}
        facts = [f for f in original.get("facts") or () if isinstance(f, dict) and f.get("fired")]
        out.append({"horizon": (original.get("horizon") or {}).get("value"), "shown": shown_of(original),
                    "colours": {f["id"]: (f.get("values") or {}).get("band") or f.get("colour") for f in facts},
                    "r": rp.get("r"), "t_ms": original.get("t_ms")})
    return out


def shown_of(original: dict) -> list:
    return [r["id"] for r in (original or {}).get("shown") or () if isinstance(r, dict) and r.get("colour") in FLAGS]


def _row_of(rows, cloid) -> "dict | None":
    if not cloid:
        return None
    return next((r for r in rows or () if any(it.get("cloid") == cloid for it in r.get("reviews") or ())), None)


def _blank() -> dict:
    return {"tickets": 0, "abandoned": 0, "changed": 0, "changed_then_added": 0, "sent": 0, "pending": 0,
            "funding_unread": 0, "bad_avoided": 0, "r_avoided": D(0), "r_missed": D(0), "changed_r": D(0),
            "net_r": D(0), "r_count": 0,
            "usd_no_stop": D(0), "no_stop": 0, "sent_r": D(0), "sent_r_count": 0}


def outcome_of(s: dict, rows) -> dict:
    """ONE SESSION'S PART OF THE TABLE: `{kind, r, usd}` — `kind` abandoned, changed, changed_then_added, sent or
    pending; `r` its R for the table (a replay's, a change's effect, a sent trade's realised R), None without one."""
    out = s.get("outcome")
    rp = s.get("replay") or {}
    risk = s.get("one_r")
    if out in ("abandoned", "changed") and rp.get("status") == "filled" and rp.get("funding") is False:
        #: ITS FUNDING NOT READ: said, not counted (AD-79)
        return {"kind": "funding_unread", "r": None, "usd": None}
    if out == "abandoned":
        if rp.get("status") not in ("filled", "not filled"):
            return {"kind": "pending", "r": None, "usd": None}
        return {"kind": "abandoned", "r": rp.get("r"), "usd": rp.get("usd")}
    row = _row_of(rows, (s.get("entry") or {}).get("cloid"))
    if out == "sent":
        r = None if row is None or row.get("r") is None else D(str(row["r"]))
        return {"kind": "sent" if row is not None else "pending", "r": r, "usd": None}
    if out == "changed":
        if row is None or rp.get("status") not in ("filled", "not filled"):
            return {"kind": "pending", "r": None, "usd": None}
        if row.get("entries") != 1:
            return {"kind": "changed_then_added", "r": None, "usd": None}
        diff = D(str(row["net"])) - D(str(rp["usd"]))
        return {"kind": "changed", "r": None if not risk else diff / D(str(risk)), "usd": diff}
    return {"kind": "pending", "r": None, "usd": None}


def table(sessions, rows) -> dict:
    """`{fact id | "all": figures}` over `sessions` — each `{session, outcome, original: drawn line, replay, one_r,
    entry: {cloid} | None}` —, every Decimal as a string, each with its counts."""
    acc: dict = {}
    for s in sessions or ():
        part = outcome_of(s, rows)
        for key in [TOTAL] + shown_of(s.get("original")):
            a = acc.setdefault(key, _blank())
            a["tickets"] += 1
            kind, r, usd = part["kind"], part["r"], part["usd"]
            a[kind] = a.get(kind, 0) + 1
            if kind == "sent":
                if r is not None:
                    a["sent_r"] += r
                    a["sent_r_count"] += 1
                continue
            if kind not in ("abandoned", "changed"):
                continue
            if r is None:
                if usd is not None:
                    a["usd_no_stop"] += -D(str(usd)) if kind == "abandoned" else D(str(usd))
                    a["no_stop"] += 1
                continue
            r = D(str(r))
            a["r_count"] += 1
            if kind == "abandoned":
                if r < 0:
                    a["bad_avoided"] += 1
                    a["r_avoided"] += -r
                else:
                    a["r_missed"] += r
                a["net_r"] += -r
            else:
                #: A CHANGE'S EFFECT: into the net only (PRD « Measure »: avoided and missed are the abandoned ones')
                a["net_r"] += r
                a["changed_r"] += r
    out = {}
    for k, a in acc.items():
        said = AVOIDED if a["net_r"] > 0 else COST if a["net_r"] < 0 else None
        out[k] = {**{x: (str(v.quantize(D("0.01"))) if isinstance(v, D) else v) for x, v in a.items()}, "said": said}
    return out
