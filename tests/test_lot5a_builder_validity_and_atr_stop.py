"""LOT 5a, PART A (framing 61 §5.0, §5.2 « L'idée », §5.4; ratified by Vincent 2026-11-14; mockup P1): a NEW strategy's
validity is 3 candles of its unit — every strategy stored keeps its own —, and the Stop « 2 × ATR 14 · 1D », frozen at
the idea's birth: Wilder's ATR 14 of the Daily candles closed at the trigger's close, the entry bound minus its multiple
for a long, plus for a short; no plan when it cannot be read."""
from __future__ import annotations

import copy
from dataclasses import replace
from decimal import Decimal as D

import pytest

from openinterests.ideas import trade_ideas as ideas
from openinterests.ideas.strategies import builder_simple
from openinterests.ideas.strategies import configuration, document as doc, evaluate as ev, starting
from openinterests.app import playbook

H, H4, DAY = 3_600_000, 4 * 3_600_000, 86_400_000
C = 1_762_948_800_000                                  # a 4h close, 12:00 UTC
NOW = "2026-11-12T12:00:00.000Z"
ATR = {"kind": "atr", "mult": "2"}


def _k(t, o, h, l, c):
    return {"t": t, "o": str(o), "h": str(h), "l": str(l), "c": str(c), "v": "1000"}


def _four():
    """59 flat 4h candles, then the trigger closing at C: a close of 103.2 above the 20-candle high of 101."""
    return [_k(C - (60 - i) * H4, 100, 101, 99, 100) for i in range(59)] + [_k(C - H4, 100, 103.5, 99.8, 103.2)]


def _daily(n=16, later=True):
    """`n` Daily candles closed by C, the last closing at 00:00 UTC of C's day: true ranges of 2, the last one's 9 (high
    105, low 96, the close before 100). By hand, with 16: Wilder's seed, the mean of the first 14 ranges, 2; then
    (2 × 13 + 9) / 14 = 2.5. `later`: the day still forming at C, its range 40 — never read."""
    day = C // DAY * DAY
    out = [_k(day - (n - i) * DAY, 100, 101, 99, 100) for i in range(n - 1)] + [_k(day - DAY, 100, 105, 96, 100)]
    return out + ([_k(day, 100, 120, 80, 100)] if later else [])


def _reading(daily):
    at = C + 20 * 60_000
    return ev.Reading(coin="X", signal_candle_ms=at // H4 * H4 - H4, at_ms=at, four_hours=_four(), daily=daily,
                      candles={"1h": []}, closed_at_ms=at // H * H,
                      ctx={"day_notional": "9000000", "mark": "103", "funding": "0", "oi_now": "1"})


def _row():
    return {"volume": D("9000000"), "spot_cvd_pct": {"24h": D("3.9")}, "cvd_perps": {"24h": D("-8800000")},
            "volume_spot": {"24h": D("27100000")}, "price_change": {"24h": D("2.1")}}


def _doc(stop=ATR, i=0):
    ident, name, rules = starting.STARTING[i]
    d = dict(copy.deepcopy(rules), schema=doc.SCHEMA, id=ident, name=name, version=1, from_version=None,
             created_at=NOW, rules_text="")
    d["result"]["composition"]["stop"] = stop
    return d


# -- the validity of a new strategy -----------------------------------------------------------------------------------

def test_a_new_strategy_is_valid_3_candles_every_stored_one_keeps_its_own():
    assert configuration.DEFAULTS["validity"] == {"kind": "candles", "n": "3"}
    assert builder_simple.fields_of(None)["candles"] == "3"
    fields = {"direction": "long", "unit": "4h", "context": [{"reading": "Spot bid", "window": "24h"}]}
    assert starting.simple_rules(fields)["result"]["composition"]["validity"] == {"kind": "candles", "n": "3"}
    assert starting.simple_rules(dict(fields, candles="6"))["result"]["composition"]["validity"]["n"] == "6"
    #: THE STARTING STRATEGIES, ALREADY PUBLISHED, AND ANY STORED ONE: their 6 read as 6, nothing rewritten
    assert {r["result"]["composition"]["validity"]["n"] for _, _, r in starting.STARTING} == {"6"}
    assert builder_simple.fields_of(_doc(stop={"kind": "signal_extreme"}))["candles"] == "6"


def test_the_builder_says_the_validity_in_candles_and_its_duration():
    """P1: « 3 candles · 12h » on 4H, « 3 candles · 3d » on Daily."""
    assert 'F.candles+" candles · "+(F.unit==="Daily"?F.candles+"d":F.candles*4+"h")' in builder_simple.SCRIPT


# -- the Stop « 2 × ATR 14 · 1D » ---------------------------------------------------------------------------------------

def test_an_atr_stop_long_is_the_bound_minus_its_multiple_of_the_daily_atr_at_the_trigger_close():
    idea, why = ideas.judge(_doc(), _reading(_daily()), _row(), sz=2)
    assert why == "", why
    #: the bound 103.2 × 1.01 → 104.23; the stop 104.23 − 2 × 2.5 on its grid; the Target 2 R from the bound
    assert idea["plan"] == {"entry": "104.23", "stop": "99.230", "target": "114.23", "r": "2", "target_kind": "2 R"}


def test_an_atr_stop_short_is_the_bound_plus_its_multiple():
    r = _reading(_daily())
    rc = replace(r, closed_at_ms=C, signal_candle_ms=C - H4)
    p = ideas.plan_of(False, "100", _four()[-1], max_over="0.01", sz=2, stop={"kind": "atr", "mult": "1.5"},
                      target={"kind": "r_multiple", "r": "2"}, reading=rc, facts=ev._Facts(rc, True))
    #: the bound 99.00; the stop 99 + 1.5 × 2.5 = 102.75; the Target 99 − 2 × 3.75
    assert (p["entry"], p["stop"], p["target"]) == ("99.00", "102.75", "91.50")


def test_an_atr_stop_is_frozen_at_the_trigger_close_a_later_day_never_moves_it():
    born = ideas.judge(_doc(), _reading(_daily(later=False)), _row(), sz=2)[0]["plan"]
    assert ideas.judge(_doc(), _reading(_daily(later=True)), _row(), sz=2)[0]["plan"] == born


@pytest.mark.parametrize("daily,undecided", [
    (_daily(n=14), False),                                  # 14 closed Daily candles: 13 ranges, 14 needed
    ("Daily candles not read", True),
    ([k for k in _daily() if k["t"] < C // DAY * DAY - DAY], True),   # the Daily closed at 00:00 UTC not read
])
def test_no_idea_is_born_with_a_guessed_atr_stop(daily, undecided):
    idea, why = ideas.judge(_doc(), _reading(daily), _row(), sz=2)
    assert idea is None and "ATR 14 · 1D" in why, why
    #: UNREAD IS NEVER A DECIDED « NO » (the judge's rule): judged again at the next pass
    assert why.startswith(ideas.UNDECIDED) is undecided


@pytest.mark.parametrize("stop,ok", [
    ({"kind": "atr", "mult": "2"}, True), ({"kind": "atr", "mult": "0.5"}, True), ({"kind": "atr", "mult": "5"}, True),
    ({"kind": "atr", "mult": "0.4"}, False), ({"kind": "atr", "mult": "5.1"}, False),
    ({"kind": "atr", "mult": "x"}, False), ({"kind": "atr"}, False), ({"kind": "atr", "mult": "2", "n": "14"}, False),
])
def test_the_atr_multiple_is_bounded(stop, ok):
    assert (doc.validate(_doc(stop)) == []) is ok


def test_the_builder_fields_carry_the_atr_stop_and_its_words():
    rules = starting.simple_rules({"direction": "long", "unit": "4h", "context": [{"reading": "Spot bid", "window": "24h"}],
                                   "stop": {"kind": "atr", "mult": "2.5"}})
    assert rules["result"]["composition"]["stop"] == {"kind": "atr", "mult": "2.5"}
    assert builder_simple.fields_of(_doc())["stop"] == ATR
    assert playbook.stop_words(ATR, True) == playbook.stop_words(ATR, False) == "2 × ATR 14 · 1D"


def test_the_stop_sheet_offers_the_atr_under_the_existing_options():
    s = builder_simple.SCRIPT
    assert '["share","%"],["atr","ATR"]]' in s and 'field("× ATR 14 · 1D"' in s
    assert 'atr:s.mult+" × ATR 14 · 1D"' in s


@pytest.mark.render
def test_the_builder_sets_the_atr_stop_and_says_the_validity(tmp_path):
    """P1 in the browser: a new 4H strategy reads « 3 candles · 12h », Daily « 3 candles · 3d »; the Stop's sheet sets
    « 2.5 × ATR 14 · 1D », which Save posts and the editor reads as the composition's stop."""
    import json
    import os
    import threading
    from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
    from playwright.sync_api import sync_playwright
    from openinterests.app import ui
    site = tmp_path / "site"
    for k, v in {**ui.assets(), **playbook.files(tmp_path)}.items():
        (site / k).parent.mkdir(parents=True, exist_ok=True)
        (site / k).write_text(v)
    posted = []

    class Hd(SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=str(site), **k)

        def log_message(self, *a):
            return

        def do_POST(self):
            posted.append((self.path, json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
            self.send_response(409)
            self.send_header("Content-Length", "2")
            self.end_headers()
            self.wfile.write(b"{}")
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Hd)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch(**({"executable_path": os.environ["OI_CHROMIUM"]} if os.environ.get("OI_CHROMIUM") else {}))
            p = b.new_page(viewport={"width": 1280, "height": 900})
            p.goto(f"http://127.0.0.1:{srv.server_address[1]}/watchlist/new/")
            assert "3 candles · 12h" in p.inner_text('[data-plan="validity"]')
            p.click('[data-unit="Daily"]')
            assert "3 candles · 3d" in p.inner_text('[data-plan="validity"]')
            p.click('[data-plan="stop"]')
            p.click('#blayer [data-seg="kind"] [data-v="atr"]')
            assert p.input_value("#bval") == "2"
            p.fill("#bval", "2.5")
            p.click('#blayer [data-sa="1"]')
            assert "2.5 × ATR 14 · 1D" in p.inner_text('[data-plan="stop"]')
            p.click("#bsave")
            p.wait_for_timeout(300)
            b.close()
    finally:
        srv.shutdown()
    saves = [x for x in posted if x[0] != "/api/strategies/counts"]
    assert saves and saves[-1][1]["fields"]["stop"] == {"kind": "atr", "mult": "2.5"}


def test_an_atr_stop_at_or_under_zero_is_refused_never_crashing_the_judging_pass():
    """Security review: a very volatile cheap asset — 5 × ATR 2.5 = 12.5 above the bound 4.04 — would put a long's stop
    under zero; refused with its reason, never a crash of the pass on the price grid."""
    r = _reading(_daily())
    rc = replace(r, closed_at_ms=C, signal_candle_ms=C - H4)
    got = ideas.plan_of(True, "4", _four()[-1], max_over="0.01", sz=2, stop={"kind": "atr", "mult": "5"},
                        target={"kind": "r_multiple", "r": "2"}, reading=rc, facts=ev._Facts(rc, True))
    assert isinstance(got, str) and "zero" in got


def test_one_strategy_failing_to_be_judged_never_stops_the_pass(monkeypatch):
    """Security review: an exception while judging one strategy on a market is isolated — said undecided, judged again
    at the next pass — and the other strategies of the pass are still judged."""
    real, calls = ideas.judge, []

    def judge(d, r, row, *, sz):
        calls.append(d["id"])
        if len(calls) == 1:
            raise ArithmeticError("a price grid on a non-positive price")
        return real(d, r, row, sz=sz)
    monkeypatch.setattr(ideas, "judge", judge)
    first, second = _doc(i=0), _doc(i=1)
    book = {"ideas": {}, "judged": {}}
    out = ideas.update(book, [first, second], _reading(_daily()), _row(), sz=2, now_ms=C + 1)
    assert len(calls) == 2
    assert out["why"][first["id"]].startswith(ideas.UNDECIDED)
    assert not any(k.startswith(first["id"]) for k in book["judged"])     # judged again at the next pass


def test_a_share_stop_rounding_to_zero_is_refused_whatever_its_kind():
    """Security review: a stop just above zero that the price grid rounds to zero is refused, for every stop kind."""
    r = _reading(_daily())
    rc = replace(r, closed_at_ms=C, signal_candle_ms=C - H4)
    #: close 0.02 on a 4-decimal size grid (price step 0.01): the stop 99 % away is 0.0002, which the grid makes 0.00
    got = ideas.plan_of(True, "0.02", _four()[-1], max_over="0.01", sz=4, stop={"kind": "share", "share": "0.99"},
                        target={"kind": "r_multiple", "r": "2"}, reading=rc, facts=ev._Facts(rc, True))
    assert isinstance(got, str) and "zero" in got
