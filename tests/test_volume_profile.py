"""The volume-profile primitive (docs/RESEARCH-INTEGRITY.md, chantier B).

The chantier's end criterion is a CALIBRATION, not a shape check: the new
primitive must recover a profile whose answer is known independently. So
the fixture is built the only way that makes the answer knowable without
tick data — a synthetic tape of (price, volume) prints whose true profile
is computed directly from the prints, then aggregated into 5m and 1h
candles. The candles are what the primitives see; the prints are the truth
they are scored against.

That construction is also the honest statement of what the primitive can
and cannot do. Spreading volume uniformly across [low, high] is still an
approximation of an unknowable distribution. What the tests below
establish is narrower and sufficient: it is a much BETTER approximation
than booking the whole bar at one price, and it degrades gracefully as the
candle interval grows.
"""
import math

from openinterests.data.compute.structure import (
    MAX_BINS_PER_CANDLE, auto_bucket, spread_profile, vprofile)

BUCKET = 100.0


def _tape():
    """A deterministic tape with a KNOWN shape: a dominant node at 100000
    and a secondary one at 100600, price wandering between them. No RNG —
    a calibration whose fixture changes run to run calibrates nothing."""
    prints = []
    t = 0
    for cycle in range(60):
        # A slow traverse up and back down, pausing (more volume) on the
        # two nodes. The pause is what makes the true POC knowable.
        for step in range(0, 13):
            price = 100000.0 + step * 50.0
            if step == 0:
                vol = 40.0            # the dominant node
            elif step == 12:
                vol = 25.0            # the secondary node at 100600
            else:
                vol = 2.0
            prints.append({"t": t, "p": price, "v": vol})
            t += 60
        for step in range(11, 0, -1):
            prints.append({"t": t, "p": 100000.0 + step * 50.0, "v": 2.0})
            t += 60
    return prints


def _true_profile(prints, bucket=BUCKET, va=0.70):
    """Ground truth: every print booked at the price it actually traded."""
    candles = [{"t": p["t"], "o": p["p"], "h": p["p"], "l": p["p"],
                "c": p["p"], "vb": p["v"], "vs": 0.0} for p in prints]
    return vprofile(candles, bucket=bucket, va=va)


def _aggregate(prints, span_s):
    """Fold prints into OHLCV candles of `span_s` seconds."""
    out, cur = [], None
    for p in prints:
        k = p["t"] // span_s
        if cur is None or cur["k"] != k:
            cur = {"k": k, "t": k * span_s, "o": p["p"], "h": p["p"],
                   "l": p["p"], "c": p["p"], "vb": 0.0, "vs": 0.0}
            out.append(cur)
        cur["h"] = max(cur["h"], p["p"])
        cur["l"] = min(cur["l"], p["p"])
        cur["c"] = p["p"]
        cur["vb"] += p["v"]
    for c in out:
        c.pop("k")
    return out


def _err(profile, truth, key):
    """Distance from the truth on one level, in buckets."""
    if profile[key] is None or truth[key] is None:
        return math.inf
    return abs(profile[key] - truth[key]) / BUCKET


def test_the_fixture_has_a_knowable_answer():
    """Guard the guard: if the tape stopped having a dominant node, every
    comparison below would be measuring noise against noise."""
    truth = _true_profile(_tape())
    assert truth["poc"] == 100000.0
    assert truth["val"] is not None and truth["vah"] is not None
    assert truth["vah"] > truth["val"]


def test_the_new_primitive_is_never_worse_on_the_poc():
    """THE CALIBRATION, first half — and the honest half.

    On 1h candles the POC barely improves (4 bins of error to 3), and the
    reason is a real limitation rather than a tuning opportunity: when a
    candle traverses its whole range, WHERE inside it price paused is
    information the OHLC simply does not carry, and uniform spreading
    does not pretend otherwise. An earlier version of this test asserted
    the new POC landed within one bin on 1h. It did — by dict insertion
    order among tied bins, not by accuracy. Making the tie-break explicit
    removed the luck and exposed the real number.
    """
    prints = _tape()
    truth = _true_profile(prints)
    hourly = _aggregate(prints, 3600)
    old = vprofile(hourly, bucket=BUCKET)
    new = spread_profile(hourly, bucket=BUCKET)
    assert _err(new, truth, "poc") <= _err(old, truth, "poc")


def test_the_poc_is_recovered_once_the_candles_stop_swamping_the_node():
    """The other side of that limitation: on 5m candles, each covering a
    fraction of the traverse, the node survives aggregation and both
    primitives find it. The defect is coarse candles, not the spread."""
    prints = _tape()
    truth = _true_profile(prints)
    fine = spread_profile(_aggregate(prints, 300), bucket=BUCKET)
    assert _err(fine, truth, "poc") <= 1.0


def test_the_new_primitive_clearly_beats_it_on_the_value_area():
    """THE CALIBRATION, second half — and the one that justifies the
    switch. The value area is what the brief's levels and its no-trade
    zone are built from, and on 1h candles the error falls threefold (3
    bins to 1) while the profile's shape goes from two bins to the true
    seven. The POC barely moves; the value area is transformed."""
    prints = _tape()
    truth = _true_profile(prints)
    hourly = _aggregate(prints, 3600)
    old = vprofile(hourly, bucket=BUCKET)
    new = spread_profile(hourly, bucket=BUCKET)
    old_err = _err(old, truth, "val") + _err(old, truth, "vah")
    new_err = _err(new, truth, "val") + _err(new, truth, "vah")
    assert new_err < old_err, (new_err, old_err)


def test_it_converges_as_the_candles_get_finer():
    """The property that makes the approximation defensible rather than
    merely different: on 5m candles — each spanning a fraction of the
    range — the recovered profile is at least as close to the truth as on
    1h, and both are close."""
    prints = _tape()
    truth = _true_profile(prints)
    fine = spread_profile(_aggregate(prints, 300), bucket=BUCKET)
    coarse = spread_profile(_aggregate(prints, 3600), bucket=BUCKET)
    assert _err(fine, truth, "poc") <= _err(coarse, truth, "poc")
    assert _err(fine, truth, "poc") <= 1.0


def test_the_point_approximation_concentrates_volume_it_never_saw():
    """The defect, stated as a measurement rather than an opinion: the old
    primitive books an hour of trade onto a handful of levels, the new one
    spreads it over the range that actually traded."""
    hourly = _aggregate(_tape(), 3600)
    old = vprofile(hourly, bucket=BUCKET)
    new = spread_profile(hourly, bucket=BUCKET)
    assert len(new["buckets"]) > 2 * len(old["buckets"])


def test_volume_is_conserved():
    """Spreading may move volume between bins; it may never create or
    destroy any. A profile whose total drifts is measuring nothing."""
    hourly = _aggregate(_tape(), 3600)
    total_in = sum(c["vb"] for c in hourly)
    total_out = sum(b["vol"] for b in spread_profile(hourly, bucket=BUCKET)["buckets"])
    assert math.isclose(total_in, total_out, rel_tol=1e-9)


def test_a_flat_candle_lands_in_one_bin():
    """h == l is a real shape (an untraded minute). It must not divide by
    a zero range."""
    flat = [{"t": 0, "o": 100000.0, "h": 100000.0, "l": 100000.0,
             "c": 100000.0, "vb": 10.0, "vs": 0.0}]
    prof = spread_profile(flat, bucket=BUCKET)
    assert prof["poc"] == 100000.0
    assert len(prof["buckets"]) == 1


def test_an_empty_series_returns_the_empty_shape():
    prof = spread_profile([], bucket=BUCKET)
    assert prof["poc"] is None and prof["buckets"] == []


def test_a_candle_too_wide_to_spread_falls_back_and_says_so():
    """A flash event would otherwise smear one bar over thousands of
    levels. The fallback is fine; a SILENT fallback is the R-01 shape, so
    it is counted."""
    wide = [{"t": 0, "o": 100000.0, "h": 100000.0 + BUCKET * (MAX_BINS_PER_CANDLE + 50),
             "l": 100000.0, "c": 100000.0, "vb": 10.0, "vs": 0.0}]
    prof = spread_profile(wide, bucket=BUCKET)
    assert prof["point_fallbacks"] == 1
    assert len(prof["buckets"]) == 1


def test_every_profile_names_the_approximation_it_used():
    """A downstream reader must never have to guess which primitive
    produced a level."""
    prof = spread_profile(_aggregate(_tape(), 3600), bucket=BUCKET)
    assert prof["spread_from"] == "uniform over [low, high]"
    assert "spread_from" not in vprofile(_aggregate(_tape(), 3600),
                                         bucket=BUCKET)


def test_the_product_primitive_is_untouched():
    """chantier B builds the primitive; SWAPPING it under the product
    moves POC/VAH/VAL in briefs and hashed cards, which is a versioned
    ruleset decision and not a refactor. This asserts the old function
    still answers exactly as before — the value-area rule was lifted into
    a shared helper, and a shared helper that changed one caller's answer
    would be the twin-drift defect wearing a fix."""
    hourly = _aggregate(_tape(), 3600)
    old = vprofile(hourly, bucket=BUCKET)
    # Recomputed here from the (h+l+c)/3 rule, independently of the module.
    from collections import Counter
    manual: Counter = Counter()
    for c in hourly:
        tp = (c["h"] + c["l"] + c["c"]) / 3
        manual[round(tp / BUCKET) * BUCKET] += c["vb"] + c["vs"]
    assert old["poc"] == max(manual, key=manual.get)
    assert {b["price"] for b in old["buckets"]} == set(manual)


def test_auto_bucket_still_drives_both_primitives():
    """Both take the same price-proportional bin, so a BTC/ETH scale
    difference cannot make one of them collapse to a single level the way
    the fixed $100 bin did on ETH in 2026-07."""
    for spot in (115000.0, 3800.0):
        bkt = auto_bucket(spot)
        candles = _aggregate(_tape(), 3600)
        assert spread_profile(candles, bucket=bkt)["poc"] is not None
        assert vprofile(candles, bucket=bkt)["poc"] is not None
