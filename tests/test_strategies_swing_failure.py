"""THE SWING FAILURE BUILDING BLOCK (Vincent, 2026-10-12): not a criterion — a strategy composed in the
Builder from the key-level condition, which gains two kinds of level (a period level of the matrix, or a
confirmed swing pivot of the condition's own candle) and two comparisons (swept above, swept below): a closed
candle's wick beyond the level and its close back at or inside it. The rejection fires at its close and keeps
the condition passing for `life` candles of its own timeframe, so other conditions can join; one rejection is
at most one recommendation (its identity is the rejection candle); the stop of a signal-candle plan stays one
step beyond the REJECTION's wick.

The goldens are the study's examples (reviews 14-swing-failure-definition) on Hyperliquid's real 4h candles,
read once on 2026-10-12 into tests/fixtures/strategies/swing_failure.json.gz: ETH on 29 Sep 12:00 UTC fires
on the swing high of 25 Sep 08:00 (2 743.0); BTC on 2 Oct 00:00 UTC is refused as a breakout. The engine's
rules (life, one signal per rejection, a pivot confirmed too late) are proven on synthetic candles."""
from __future__ import annotations

import copy
import gzip
import json
from datetime import datetime, timezone
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.ideas.strategies import catalogue, composer, document as doc, engine
from openinterests.ideas.strategies import evaluate as ev, momentum, store, words
from tests.test_strategies_builder_v4 import page  # noqa: F401 — the Builder served, as its own tests serve it
from tests.profile_scene import allocated_at as _allocated_at
from tests.account_scene import mine

FIXTURE = json.loads(gzip.open(Path(__file__).parent / "fixtures" / "strategies" / "swing_failure.json.gz").read())
H4 = ev.H4
T = "2026-10-12T08:00:00.000Z"


def ms(*a):
    return int(datetime(*a, tzinfo=timezone.utc).timestamp() * 1000)


def _k(row):
    return {"t": row[0], "o": D(row[1]), "h": D(row[2]), "l": D(row[3]), "c": D(row[4]), "v": D(row[5])}


def real(coin, signal_ms):
    x = FIXTURE[coin]
    four, daily = [_k(r) for r in x["4h"]], [_k(r) for r in x["1d"]]
    return ev.Reading(coin=coin, signal_candle_ms=signal_ms, at_ms=signal_ms + H4, daily=daily, four_hours=four,
                      ctx={"day_notional": "1000000000", "mark": "1", "funding": "0", "oi_now": "1"})


def sweep(cmp="swept_above", *, kind="pivot", candle="4H", life=None, again=None, **extra):
    p = {"candle": candle}
    if kind == "pivot":
        p.update(kind="pivot", side="high" if cmp == "swept_above" else "low", strength="2")
    else:
        p.update(level="prev_high", period="Weekly")
    if life is not None:
        p["life"] = life
    if again is not None:
        p["again"] = again
    p.update(extra)
    return {"element": "level.condition", "comparison": cmp, "values": [], "params": p}


SIGNAL_PLAN = {"direction": "short", "entry": {"kind": "signal_candle", "timeframe": "4h", "max_over": "0.01"},
               "stop": {"kind": "signal_extreme"}, "target": {"kind": "r_multiple", "r": "2"},
               "validity": {"kind": "candles", "n": "6"}}
DROP = {"element": "m.change", "comparison": "at_most", "values": ["-0.01"], "params": {"window": "4h"}}


def composed(criteria, comp=SIGNAL_PLAN):
    d = {k: v for k, v in momentum.version(6).items() if k != "sha256"}
    d["id"] = "sfp"
    d["selection"] = dict(d["selection"], criteria=[copy.deepcopy(c) for c in criteria])
    d["result"] = {"kind": "plan:composed", "template": {}, "composition": copy.deepcopy(comp)}
    return d


# -- the goldens, on real candles ----------------------------------------------------------------------

def test_eth_on_29_september_fires_on_the_swing_high_of_25_september():
    v = ev.judge(sweep(), real("ETH", ms(2026, 9, 29, 12)))
    assert v.state == ev.PASS and v.at_ms == ms(2026, 9, 29, 16)
    assert "2750.0" in v.value and "2674.3" in v.value and "2743.0" in v.value and "25 Sep 08:00 UTC" in v.value
    a = ev.sweep_anchor(composed([sweep()]), real("ETH", ms(2026, 9, 29, 12)))
    assert (a["t"], a["close_ms"], D(a["high"]), D(a["close"]), D(a["level"])) == (
        ms(2026, 9, 29, 12), ms(2026, 9, 29, 16), D("2750.0"), D("2674.3"), D("2743.0"))


def test_btc_on_2_october_is_refused_as_a_breakout_its_reason_in_words():
    v = ev.judge(sweep(), real("BTC", ms(2026, 10, 2, 0)))
    assert v.state == ev.FAIL
    #: the wick (85 534) crossed the untouched highs; the most recent of them is 28 Sep 00:00's, the close above
    assert v.reason == "breakout: the 4h close 85481.0 above 84978.0 (swing high of 28 Sep 00:00 UTC), not a failure"


def test_the_preview_shows_a_sweep_s_value_as_its_words():
    v = ev.judge(sweep(), real("ETH", ms(2026, 9, 29, 12)))
    assert words.shown(v.element, v.value) == v.value


def test_eth_s_plan_stops_one_step_above_the_rejection_wick():
    d = composed([sweep()])
    assert doc.validate(d) == []
    got = composer.plan(d, real("ETH", ms(2026, 9, 29, 12)), sz=FIXTURE["ETH"]["sz_decimals"], capital_usd="500", daily_full=[])
    assert (D(got["reference_price"]), D(got["initial_stop"])) == (D("2674.3"), D("2750.1"))
    assert got["sweep"]["close_ms"] == ms(2026, 9, 29, 16)


# -- synthetic candles: the engine's rules ----------------------------------------------------------------

T0 = ms(2026, 9, 1, 0)
#: 40 flat candles first: a 4h price change reads 50 closed candles at least
B = 40


def flat(n):
    return [{"t": T0 + i * H4, "o": D(100), "h": D("100.5"), "l": D("99.5"), "c": D(100), "v": D(1)} for i in range(n)]


def put(cs, i, **kw):
    cs[i] = dict(cs[i], **{k: D(str(v)) for k, v in kw.items()})


def scene(n=B + 40):
    """A swing high 110 at B+10 (confirmed at the close of B+12), a rejection at B+20 (high 111, close 105)."""
    cs = flat(n)
    put(cs, B + 10, h=110)
    put(cs, B + 20, h=111, c=105)
    for i in range(B + 21, n):
        put(cs, i, o=105, h="105.5", l="104.5", c=105)
    return cs


def at(cs, i):
    return at_(cs, i)


def at_(cs, i):
    return ev.Reading(coin="X", signal_candle_ms=cs[i]["t"], at_ms=cs[i]["t"] + H4, daily=[], four_hours=cs[:i + 1],
                      ctx={"day_notional": "1000000000", "mark": str(cs[i]["c"]), "funding": "0", "oi_now": "1"})


@pytest.fixture
def root(tmp_path):
    _allocated_at(tmp_path, "500", "2026-10-02T10:00:00.000Z")
    _activate(tmp_path, "sfp", T0)                                      # activated before every scene's candle
    return tmp_path


def passes(root, d, cs, idx):
    """The engine's passes at the closes of candles `idx`: each its recommendations, written the engine's way."""
    ids = []
    for i in idx:
        recs, _why = engine.judge(d, {"X": at(cs, i)}, root=root, sizes={"X": 2}, daily_full=lambda c: [],
                                  close_ms=cs[i]["t"] + H4, issued_at=f"pass {i}")
        for r in recs:
            ids.append((i, r["id"], engine._write_new(root, r)))
    return ids


def key(cs, i):
    return f"sfp--X-{cs[i]['t'] + H4}"


def test_two_passes_during_the_life_emit_one_recommendation_the_first_record_kept(root):
    cs, d = scene(), composed([sweep()])
    got = passes(root, d, cs, [B + 20, B + 21, B + 25])
    assert [x[1] for x in got] == [key(cs, B + 20)] * 3 and [x[2] for x in got] == [True, False, False]
    kept = engine.recommendations(root)
    assert len(kept) == 1 and kept[0]["issued_at"] == f"pass {B + 20}"


def test_the_life_counts_candles_of_the_rejection_and_a_close_back_beyond_ends_it():
    cs = scene()
    assert ev.judge(sweep(life="12"), at(cs, B + 32)).state == ev.PASS     # 12 candles after the rejection
    assert ev.judge(sweep(life="12"), at(cs, B + 33)).state == ev.FAIL     # 13: over
    assert ev.judge(sweep(), at(cs, B + 32)).state == ev.PASS              # 12 by default
    put(cs, B + 24, h="110.5", c="110.2")                                  # a close above the level
    v = ev.judge(sweep(), at(cs, B + 25))
    assert v.state == ev.FAIL and v.reason.startswith("level broken: a 4h close above 110")


def test_a_pivot_confirmed_after_the_rejection_candle_opened_cannot_be_swept_by_it():
    cs = flat(B + 20)
    put(cs, B + 5, h=111, c=105)                 # a wick above 110 — before the pivot of B+10 exists
    put(cs, B + 4, h=112)                        # B+5 is no pivot itself (a higher high beside it)
    put(cs, B + 10, h=110)
    v = ev.judge(sweep(life="12"), at(cs, B + 12))   # the pivot of B+10 confirmed at B+12's close
    assert v.state == ev.FAIL


def test_a_new_rejection_of_the_same_level_is_a_new_signal_unless_the_level_is_spent(root):
    cs = scene()
    put(cs, B + 30, h="110.8", l="103.5", c=104)  # a second rejection of the swing high 110
    for name in ("again", "once"):
        (root / name).mkdir()
        (mine(root / name) / "profile.json").write_text((mine(root) / "profile.json").read_text())
        _activate(root / name, "sfp", T0)
    got = passes(root / "again", composed([sweep(again="yes")]), cs, [B + 20, B + 30])
    assert [x[1] for x in got if x[2]] == [key(cs, B + 20), key(cs, B + 30)]
    got = passes(root / "once", composed([sweep(again="no")]), cs, [B + 20, B + 30])
    assert [x[1] for x in got if x[2]] == [key(cs, B + 20)]


def drop_at(k):
    """The scene, its closes lowered from candle k: the 4h change at k is −3.8 %."""
    cs = scene()
    for i in range(k, len(cs)):
        put(cs, i, o=104 if i == k else 101, h="104.5" if i == k else "101.5", l="100.5", c=101)
    return cs


def test_a_second_condition_joining_within_the_life_fires_once_at_its_close(root):
    k = B + 23
    cs, d = drop_at(k), composed([sweep(), DROP])
    got = passes(root, d, cs, range(B + 20, B + 30))
    assert [(x[0], x[2]) for x in got] == [(k, True)]
    r = engine.recommendations(root)[0]
    assert r["id"] == key(cs, B + 20)                                         # identified by its rejection
    assert r["entry"]["reference_price"] == "101" and r["entry"]["worst_entry"] == "99.99"
    assert r["stop"] == "111.01"                                             # beyond the REJECTION's wick
    assert r["target"]["price"] == "77.95"                                   # 2 R at k's prices
    assert r["valid_until_ms"] == cs[k]["t"] + H4 + 6 * H4                   # valid from k's close
    size = (D(500) * D(d["risk"]["risk_per_plan"]) / D("11.02")).quantize(D("0.01"), rounding="ROUND_DOWN")
    assert r["risk"]["size"] == str(size)


def test_a_second_condition_joining_after_the_life_fires_nothing(root):
    cs, d = drop_at(B + 23), composed([sweep(life="2"), DROP])
    assert passes(root, d, cs, range(B + 20, B + 30)) == []


# -- the format, the cadence, the direction ----------------------------------------------------------------

def test_the_level_condition_s_new_parameters_and_their_refusals():
    assert doc.validate(composed([sweep()])) == []
    assert doc.validate(composed([sweep(kind="period")])) == []
    assert doc.validate(composed([sweep(life="12", again="no")])) == []
    errs = lambda c: "; ".join(doc.validate(composed([c])))                 # noqa: E731
    #: A CLOSE BEYOND THE LAST CONFIRMED PIVOT (M3, revision 4): on its own side; any other reading refused
    assert errs(dict(sweep(), comparison="closes_above")) == ""
    assert "closes below reads a swing low" in errs(dict(sweep(), comparison="closes_below"))
    assert "a swing pivot is read by a sweep or a close beyond it" in errs(dict(sweep(), comparison="crossed_up"))
    assert "swept above reads a swing high" in errs(sweep(side="low"))
    assert "life" in errs(sweep(life="0")) and "life" in errs(sweep(life="x"))
    assert "life and again belong to a sweep" in errs(dict(sweep(kind="period", life="3"), comparison="closes_above"))
    assert "a period level names its level and period" in errs(sweep(kind="period", side="high"))
    #: the levels saved before keep their fingerprint: no new parameter is written for them
    old = {"element": "level.condition", "comparison": "closes_above", "values": [],
           "params": {"candle": "4H", "level": "prev_high", "period": "Weekly"}}
    assert doc.validate(composed([old])) == []


def _saved(root, criteria, comp=SIGNAL_PLAN):
    """A version written before the timeframe mandate — the 4h clock and its composition of then — as the store keeps
    them: the sweep's 4h guard is theirs."""
    from openinterests.ideas.strategies import editor as edmod
    store.seed(root)
    rules = json.loads(json.dumps(edmod.NEW_RULES))
    rules["clock"] = "4h-close"
    rules["selection"]["criteria"] = criteria
    rules["result"]["composition"] = copy.deepcopy(comp)
    store.create(root, ident="sfp", name="Sfp", rules=rules, now=T)
    return store.save(root, "sfp", now=T)


def test_a_sweep_on_the_1h_candle_is_refused_at_activation(tmp_path):
    _saved(tmp_path, [sweep(candle="1H")])
    with pytest.raises(store.StoreRefusal, match="a sweep on the 1H candle needs a clock faster than the 4h close"):
        store.activate(tmp_path, "sfp", now=T)
    assert store.cadence(composed([sweep(candle="1D")])) is None and store.cadence(composed([sweep()])) is None


def test_swept_above_reads_short_swept_below_long_both_ways():
    assert store.contradiction(composed([sweep()])) is None
    assert store.contradiction(composed([sweep("swept_below")], dict(SIGNAL_PLAN, direction="long"))) is None
    assert store.contradiction(composed([sweep()], dict(SIGNAL_PLAN, direction="long"))) == "Swept above is Short, the plan Long"
    assert store.contradiction(composed([sweep("swept_below")])) == "Swept below is Long, the plan Short"
    with pytest.raises(store.StoreRefusal, match="Swept above is Short, the plan Long"):
        _saved(Path(__import__("tempfile").mkdtemp()), [sweep()], dict(SIGNAL_PLAN, direction="long"))


def test_the_words_of_a_sweep():
    assert words.criterion(sweep()) == ("Level", "4H", "swing high swept above · confirmed by 2 · valid 12 candles · fires again")
    assert words.criterion(sweep(kind="period", again="no", life="6"))[2] == \
        "Previous High · Weekly swept above · valid 6 candles · fires once"
    assert words.summary(composed([sweep()]))[2]["text"].split(" · ")[2] == "stop one step above the rejection candle's wick"
    lv = catalogue.payload()["levels"]
    assert {"swept_above", "swept_below"} <= set(lv["comparisons"])
    assert (lv["kinds"], lv["sides"], lv["strengths"]) == (["period", "pivot"], ["high", "low"], ["2", "3", "5"])


def test_the_existing_level_conditions_are_judged_as_before():
    cs = scene()
    old = {"element": "level.condition", "comparison": "closes_above", "values": [],
           "params": {"candle": "4H", "level": "prev_high", "period": "4H"}}
    got = ev.judge(old, at(cs, B + 20))
    engine_s = ev.judge({"element": "level.key", "comparison": "closes_above", "values": [],
                         "params": {"timeframe": "4H", "element": "prev_high"}}, at(cs, B + 20))
    assert (got.state, got.value, got.at_ms, got.reason) == (engine_s.state, engine_s.value, engine_s.at_ms, engine_s.reason)
    assert got.state == ev.PASS                                              # 105 above the 4H previous high 100.5


# -- the Builder's sheet and card (the validated mockups) ---------------------------------------------------

@pytest.mark.render
@pytest.mark.parametrize("page", [400], indirect=True)
@pytest.mark.retired
def test_the_add_level_sheet_and_the_sweep_card(page):
    from tests.test_strategies_builder_page import converted
    from tests.test_strategies_builder_v4 import draft, sec
    p, root, _w = page
    #: A SWEEP IS A SETUP'S EVENT (Vincent, 2026-10-27): added in the Setup, on the Timeframe's candle — never chosen apart
    p.click("#badd-setup")
    p.click("#blayer .pick[data-add='level:swept']")
    assert p.inner_text('#blayer .field >> nth=0').startswith("Kind")
    p.click('#blayer [data-seg=kind] [data-v=pivot]')
    p.click('#blayer [data-seg=cmp] [data-v=swept_above]')
    assert p.locator('#blayer [data-seg=candle]').count() == 0 and p.inner_text("#blayer .fixed") == "4H"
    assert p.locator('#blayer [data-seg=cmp] [data-v=closes_above]').count() == 0
    for label in ("Pivot", "Confirmed by", "Valid", "Fires again"):
        assert p.locator("#blayer .field label", has_text=label).count() == 1
    assert p.input_value('#blayer [data-num=life]') == "12" and "candles · 48 h" in p.inner_text("#blayer")
    p.fill('#blayer [data-num=life]', "6")
    assert "candles · 24 h" in p.inner_text("#blayer")
    p.fill('#blayer [data-num=life]', "12")
    p.click('#blayer .sheetf button:has-text("Add")')
    converted(p)                                                       # Momentum's v6: its conversion said, first
    lv = [c for c in draft(root)["selection"]["criteria"] if c["element"] == "level.condition"]
    assert [(c["comparison"], c["params"]) for c in lv] == [("swept_above", {
        "candle": "4H", "kind": "pivot", "side": "high", "strength": "2", "life": "12", "again": "yes"})]
    assert [c.get("role") for c in lv] == ["setup"]
    card = p.locator('#bcrit [data-rsec="setup"] .kcard[data-li]')
    #: THE MOVEMENT ON ITS CARD, THE LEVEL ON ITS ROW (Playbook v15)
    assert card.locator(".knm").text_content() == "Swept above, closed back under" and card.locator(".dir").count() == 0
    assert card.locator(".kval").inner_text() == "valid 12 candles · fires again"
    level = p.inner_text("#blevel")
    assert "Swing high" in level and "Pivot confirmed by 2" in level


@pytest.mark.render
@pytest.mark.parametrize("page", [400], indirect=True)
@pytest.mark.retired
def test_the_plan_s_stop_reads_beyond_the_wick_with_a_sweep(page):
    from tests.test_strategies_builder_v4 import sec
    p, root, _w = page
    rules = doc.rules(store.load(root, momentum.ID, 6))
    for cmp, direction, said in (("swept_above", "short", "Above the wick"), ("swept_below", "long", "Under the wick")):
        rules["selection"]["criteria"] = [sweep(cmp)]
        rules["result"] = {"kind": "plan:composed", "template": {},
                           "composition": dict(copy.deepcopy(SIGNAL_PLAN), direction=direction)}
        store.edit(root, momentum.ID, rules=rules, now=T)
        p.reload()
        p.wait_for_selector("#bcrit .kcard[data-li]", state="attached")
        sec(p, "trade")
        assert p.inner_text("#bexits [data-rm=stop] .pv") == said


def test_a_disabled_choice_does_not_look_choosable():
    """Vincent, 2026-10-12: « le choix 1H ne doit pas sembler activable » — a disabled segment is greyed, not only
    unclickable (found on the real screens: 1H was disabled but looked like 4H and Daily)."""
    from pathlib import Path
    from openinterests.app import builder_page
    assert ".seg button:disabled{opacity:.3;cursor:default}" in Path(builder_page.__file__).read_text()


# -- the replay's findings, decided by Vincent (2026-10-12) ------------------------------------------------

def _activate(root, ident, at_ms):
    from openinterests.ideas import activations
    p = Path(root) / activations.PATH
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a") as f:
        f.write(json.dumps({"strategy": ident, "version": 1, "event": "activate", "sha256": "x",
                            "at": engine.rec.iso(at_ms)}) + "\n")


def test_a_rejection_before_the_activation_is_missed_never_issued_late(root):
    """Replay finding 2: activated two candles after a rejection, the first pass issued it at its own prices.
    Vincent: only rejections after the activation — one before is missed."""
    cs, d = scene(), composed([sweep()])
    _activate(root, d["id"], cs[B + 22]["t"])                                 # after the rejection's close
    recs, why = engine.judge(d, {"X": at(cs, B + 23)}, root=root, sizes={"X": 2}, daily_full=lambda c: [],
                             close_ms=cs[B + 23]["t"] + H4, issued_at="pass")
    assert recs == [] and why["X"].startswith("rejection of ") and why["X"].endswith("before the strategy's activation")
    _activate(root, d["id"], cs[B + 19]["t"])                                 # a new activation before it
    recs, _ = engine.judge(d, {"X": at(cs, B + 23)}, root=root, sizes={"X": 2}, daily_full=lambda c: [],
                           close_ms=cs[B + 23]["t"] + H4, issued_at="pass")
    assert [r["id"] for r in recs] == [key(cs, B + 20)]


def test_a_newer_rejection_carries_the_combined_signal(root):
    """Replay finding 3, Vincent: the most recent rejection carries the signal — one signal, its stop beyond its
    own wick; the older rejection is replaced."""
    k = B + 25
    cs = drop_at(k)
    put(cs, B + 22, h="110.8", c="105")                                       # a second rejection of the same high
    d = composed([sweep(), DROP])
    got = passes(root, d, cs, range(B + 20, B + 30))
    assert [(x[0], x[1], x[2]) for x in got] == [(k, key(cs, B + 22), True)]
    assert engine.recommendations(root)[0]["stop"] == "110.81"


@pytest.mark.parametrize("at", [None, "not a date"])
def test_without_a_readable_activation_no_rejection_is_issued(tmp_path, at):
    """Vincent, 2026-10-12: the activation filter must not be skipped when its date is absent or unreadable —
    a newly activated strategy never issues an old rejection."""
    _allocated_at(tmp_path, "500", "2026-10-02T10:00:00.000Z")
    if at is not None:
        from openinterests.ideas import activations
        p = Path(tmp_path) / activations.PATH
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"strategy": "sfp", "version": 1, "event": "activate", "sha256": "x", "at": at}) + "\n")
    cs, d = scene(), composed([sweep()])
    recs, why = engine.judge(d, {"X": at_(cs, B + 20)}, root=tmp_path, sizes={"X": 2}, daily_full=lambda c: [],
                             close_ms=cs[B + 20]["t"] + H4, issued_at="pass")
    assert recs == [] and why["X"] == "the strategy's activation time is not readable: no rejection is issued"
