"""THE EQUIVALENCE PROOF (mandate §8.1): the exported Momentum documents, judged by the
evaluator and the plan template on the inputs the engine read, give back for the 32
recorded rules-v3 detections the first exclusion reason of every contract, the ranking,
and every issued plan with its numbers, to the last decimal.

What the record does not keep is proved as far as it goes and named, never hidden:
- the UNDEMONSTRATED PART — contracts whose outcome needs a read the record does not
  keep (the open interest and funding of an excluded contract, the reads of a structure
  planned before): every criterion before those reads passes, and the first one that
  does not is that read, undecidable; a structure planned before is recognised by its
  identity;
- the KNOWN GAP — the plans of 2 Oct 13:23 → 3 Oct 13:54 UTC followed the template
  before #715 (Vincent, 2026-10-07: « garder v3 / v4, écart nommé »)."""
from __future__ import annotations

import datetime
import gzip
import json
from decimal import Decimal as D
from pathlib import Path

from openinterests.research.momentum_breakout import indicators, pivot4h
from openinterests.research.strategies import evaluate as ev, momentum, template

HERE = Path(__file__).parent / "fixtures" / "strategies" / "momentum"
INPUTS = json.loads(gzip.open(HERE / "inputs.json.gz").read())
EXPECTED = json.loads(gzip.open(HERE / "expected.json.gz").read())
DAY, H4 = ev.DAY, ev.H4
_k = lambda r: {"t": r[0], "o": D(r[1]), "h": D(r[2]), "l": D(r[3]), "c": D(r[4]), "v": D(r[5])}  # noqa: E731
C1 = {c: [_k(r) for r in rows] for c, rows in INPUTS["candles"]["1d"].items()}
C4 = {c: [_k(r) for r in rows] for c, rows in INPUTS["candles"]["4h"].items()}
CTX_READS = ("ctx.oi_vs_72h", "ctx.oi_vs_24h", "ctx.funding")
UNRECORDED = ("open interest not rising", "Hyperliquid open-interest history missing",
              "funding above threshold", "funding extreme", "funding unknown")
#: v3's template as applied from 2026-10-03 13:54 UTC (#715); before, another one.
V3_TEMPLATE_FROM = "2026-10-03T13:54:00.000Z"
KNOWN_GAP = {("h4-2026-10-02T12", "HBAR"), ("h4-2026-10-02T12", "WLD"),
             ("h4-2026-10-03T04", "BTC"), ("h4-2026-10-03T08", "WLD")}


def _readings(di, de):
    sig = di["signal_candle_ms"]
    day = datetime.datetime.fromtimestamp(sig // DAY * DAY / 1000, datetime.timezone.utc).strftime("daily-%Y-%m-%d")
    cache = EXPECTED["context"].get(day, {})
    comps = {}
    for n in ("BTC", "ETH"):
        cs = [k for k in C1[n] if k["t"] + DAY <= sig][-indicators.WINDOW:]
        comps[n] = (indicators.change(cs, 1), indicators.change(cs, 7))
    for coin in di["liquid"]:
        reads = di["reads"].get(coin)
        ctx = ({k: reads[k] for k in ("day_notional", "funding", "oi_now", "mark")} if reads else
               {"day_notional": "1e15", "funding": None, "oi_now": None, "mark": None})
        d3 = ((D(reads["oi_d3"]), int(reads["oi_d3_at_ms"])) if reads else
              (lambda x: None if x is None else (D(x[0]), x[1]))(di["oi_d3"].get(coin)))
        cached = cache.get(coin)
        yield coin, ev.Reading(coin=coin, signal_candle_ms=sig, at_ms=di["decision_ms"],
                               daily=cached if isinstance(cached, str) else C1.get(coin, "daily candle not served"),
                               four_hours=C4.get(coin, "4h candles not read"), ctx=ctx, oi_d3=d3, comparators=comps)


def _all():
    for di, de in zip(INPUTS["detections"], EXPECTED["detections"]):
        doc = momentum.version(de["version"])
        yield di, de, doc, {coin: ev.evaluate(doc, r) for coin, r in _readings(di, de)}


def test_every_first_reason_is_the_engine_s_or_named_undemonstrated():
    proved = undemonstrated = 0
    for di, de, doc, outs in _all():
        chosen = {c["coin"] for c in de["candidates"]}
        for coin, out in outs.items():
            recorded = de["excluded"].get(coin)
            if coin in chosen:
                assert out["selected"], (de["scan_id"], coin, out["first"])
                proved += 1
            elif recorded is not None and recorded not in UNRECORDED:
                assert out["first"].reason == recorded, (de["scan_id"], coin, recorded, out["first"])
                proved += 1
            else:                                   # excluded on an unrecorded read, or planned before
                before = [v for v in out["verdicts"] if v.element not in CTX_READS]
                assert all(v.state == ev.PASS for v in before), (de["scan_id"], coin)
                assert out["first"].element in CTX_READS and out["first"].state == ev.UNDECIDABLE
                if coin in de["planned_before"]:
                    facts = pivot4h.structure_facts([k for k in C4[coin] if k["t"] <= di["signal_candle_ms"]])
                    assert pivot4h.identity(coin, facts["structure"]) == de["planned_before"][coin]
                undemonstrated += 1
    #: 30 exclusions on an unrecorded open interest or funding + 26 structures planned before
    assert (proved, undemonstrated) == (2194, 30 + 26)


def test_the_ranking_is_the_engine_s_and_no_rank_withholds_a_plan_any_more():
    """The order is the engine's on the 32 detections. Since 2026-10-08 (Vincent) every
    eligible structure is a plan: the only ones the record kept as « candidate » — by
    rank, beyond the six — are FET and STRK at h4-2026-10-06T04, plans now."""
    changed = []
    for di, de, doc, outs in _all():
        found = [{"coin": c, "day_notional": D(di["reads"][c]["day_notional"])}
                 for c, out in outs.items() if out["selected"] and c in di["reads"]]
        ranked = pivot4h.rank(found)
        assert [(c["coin"], c["rank"]) for c in ranked] == [(c["coin"], c["rank"]) for c in de["candidates"]], de["scan_id"]
        assert all(c["state"] == "plan" for c in ranked)
        changed += [(de["scan_id"], c["coin"]) for c in de["candidates"] if c["state"] != "plan"]
    assert changed == [("h4-2026-10-06T04", "FET"), ("h4-2026-10-06T04", "STRK")]


def test_the_two_structures_once_withheld_by_rank_get_a_priced_plan_under_v6():
    """h4-2026-10-06T04: 8 structures, 6 plans recorded; FET and STRK, ranked 7 and 8,
    were « candidate ». Under v6 each gets its plan, priced like any other."""
    di = next(d for d in INPUTS["detections"] if d["scan_id"] == "h4-2026-10-06T04")
    de = next(d for d in EXPECTED["detections"] if d["scan_id"] == "h4-2026-10-06T04")
    assert [c["coin"] for c in de["candidates"] if c["state"] == "candidate"] == ["FET", "STRK"]
    sig = di["signal_candle_ms"]
    for coin in ("FET", "STRK"):
        got = template.plan(momentum.version(6), {"facts": pivot4h.structure_facts([k for k in C4[coin] if k["t"] <= sig]),
                                                  "mark": di["reads"][coin]["mark"]},
                            sz=INPUTS["sz_decimals"][coin], capital_usd="500",
                            daily=[k for k in C1[coin] if k["t"] + DAY <= sig + H4], decision_ms=di["decision_ms"])
        assert isinstance(got, dict) and D(got["size_ref"]) > 0 and D(got["buy_limit"]) > D(got["initial_stop"]), (coin, got)


def test_every_plan_and_its_numbers_to_the_last_decimal_but_the_named_gap():
    same, gap = 0, set()
    for di, de, doc, _outs in _all():
        issued = {EXPECTED["plans"][p]["instrument"]: EXPECTED["plans"][p] for p in de["plans"]}
        for c in (c for c in de["candidates"] if c["state"] == "plan"):
            coin, sig = c["coin"], di["signal_candle_ms"]
            got = template.plan(
                doc, {"facts": pivot4h.structure_facts([k for k in C4[coin] if k["t"] <= sig]),
                      "mark": di["reads"][coin]["mark"]},
                sz=INPUTS["sz_decimals"][coin], capital_usd="500",
                daily=[k for k in C1[coin] if k["t"] + DAY <= sig + H4], decision_ms=di["decision_ms"])
            want = issued.get(coin)
            matches = isinstance(got, dict) and want is not None and all(
                got[k] == want[k] for k in want if k not in ("instrument", "scan_id"))
            if matches:
                same += 1
            else:
                gap.add((de["scan_id"], coin))
                assert ev_iso(di["decision_ms"]) < V3_TEMPLATE_FROM, (de["scan_id"], coin, got, want)
    assert same == 22 and gap == KNOWN_GAP


def ev_iso(ms: int) -> str:
    from openinterests.research.momentum_breakout import record
    return record.iso(ms)


def test_the_document_s_floor_above_b_moves_the_target_on_doge_s_real_detection():
    """DOGE #15 (6 Oct 04:00 UTC, v3): the Target 0.098194 was B's own top, 1.1 % above
    B; under v4's rule the same inputs give the swing high 0.10106 (Vincent, 2026-10-07)."""
    di = next(d for d in INPUTS["detections"] if d["scan_id"] == "h4-2026-10-06T04")
    sig = di["signal_candle_ms"]
    cand = {"facts": pivot4h.structure_facts([k for k in C4["DOGE"] if k["t"] <= sig]),
            "mark": di["reads"]["DOGE"]["mark"]}
    daily = [k for k in C1["DOGE"] if k["t"] + DAY <= sig + H4]
    targets = {n: template.plan(momentum.version(n), cand, sz=INPUTS["sz_decimals"]["DOGE"], capital_usd="500",
                                daily=daily, decision_ms=di["decision_ms"])["target"]["price"] for n in (3, 4)}
    assert targets == {3: "0.098194", 4: "0.10106"}
