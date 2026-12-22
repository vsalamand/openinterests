"""THE TICKET FILLED FROM THE EVENT (epic-spotting-notifications, story 7.3; technical design AD-16, AD-21; contract
`ticket_fill`; screens validated in openinterests-reviews/95-spotting-notifications and 96-value-measure):

- the pure rule (`spotting.fill`): a level event's stop one price step beyond its candles' adverse extreme, a funding
  flip's the nearest key level against the side, the target the first key level beyond the price, none when none —
  the story's own figures (SOL, HYPE, TIA, BTC);
- the route `POST /api/asset/spotting-fill {event_id, base}`: its four refusals, each writing nothing; its success
  writing stop and target only, through `Desk.prepare` (direction only on a blank ticket, the side drawn); its
  `filled` line; never an order;
- the target rule (AD-16): a ticket of an account that is not the trader's, with a stop and no target, is sized on the
  stop alone and shows no RR row; the trader's ticket gives no figures without its target, as served."""
from __future__ import annotations

import json
from decimal import Decimal as D

import pytest

from openinterests.account import files as af
from openinterests.account import request as R
from openinterests.app import asset_page
from openinterests.app import web_decide as W
from openinterests.execution.l4 import intention
from openinterests.market import daily_cache, kept_candles
from openinterests.orders import manual
from openinterests.spotting import detect as dt
from openinterests.spotting import fill as sf
from openinterests.spotting import live, store
from tests.test_asset_page import scene, text
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

H, DAY = dt.H, dt.DAY
OTHER = "0x" + "d4" * 20


# -- the pure rule, the story's figures ----------------------------------------------------------------------------------

def _k(t, o, h, low, c):
    return {"t": t, "o": D(o), "h": D(h), "l": D(low), "c": D(c), "v": D(1)}


def _event(kind, close_ms, *, coin="SOL", level=("PDL", "181.98"), extreme=None, move=None, mean=None):
    names = [] if kind == dt.FUNDING_FLIP else [level[0]]
    return {"id": dt.event_id(coin, kind, names, close_ms), "coin": coin, "kind": kind,
            "levels": [] if kind == dt.FUNDING_FLIP else [{"name": level[0], "price": level[1]}],
            "close_ms": close_ms, "close": "182.4", "extreme": extreme, "move": move, "mean_rate": mean,
            "bridged_hour_ms": None}


SOL_LEVELS = [{"name": "PDH", "price": "188.90"}, {"name": "PDL", "price": "181.98"},
              {"name": "PWH", "price": "196.20"}, {"name": "PWL", "price": "176.10"}]


@pytest.mark.parametrize("price,szd", (("181.96", 2), ("101498", 5), ("5.62", 1), ("0.003925", 0), ("30.43", 2)))
def test_the_price_step_is_the_smallest_increment_representable_price_allows(price, szd):
    """AD-16: `price_step` is `representable_price`'s grid at that price: a price one step off rounds back onto itself."""
    step = sf.price_step(D(price), szd)
    for x in (D(price), D(price) - step, D(price) + step):
        got = intention.representable_price(float(x), side=intention.BUY, sz_decimals=szd, ecart=D(0))
        assert D(str(got)) == x, (x, got)
    #: AND NOTHING FINER: half a step is not a price
    half = D(price) + step / 2
    assert D(str(intention.representable_price(float(half), side=intention.BUY, sz_decimals=szd, ecart=D(0)))) != half


def test_a_sweep_s_stop_is_one_step_beyond_its_candle_and_the_target_the_next_level_each_side():
    """SP-UJ-1: SOL swept PDL $181.98 at 15:00, wick low $181.96, high $183.40, price $183.20 — Long: stop $181.95,
    target PDH $188.90; Short: stop $183.41, target PDL $181.98."""
    close = 15 * H
    e = _event(dt.RECLAIM, close, extreme="181.96", move=dt.UP)
    candles = [_k(close - H, "182.5", "183.40", "181.96", "182.4")]
    assert sf.fill(e, "long", D("183.20"), SOL_LEVELS, 2, candles) == {"stop": D("181.95"), "target": D("188.90")}
    assert sf.fill(e, "short", D("183.20"), SOL_LEVELS, 2, candles) == {"stop": D("183.41"), "target": D("181.98")}
    #: THE CANDLE NOT KEPT: the record's own extreme, on its side only
    assert sf.fill(e, "long", D("183.20"), SOL_LEVELS, 2, [])["stop"] == D("181.95")
    assert sf.fill(e, "short", D("183.20"), SOL_LEVELS, 2, []) == {"unread": True}


def test_a_price_at_or_past_the_stop_refuses_stop_passed():
    """SP-REQ-31: SOL at $181.80 at 15:41, Long: « Price passed the stop $181.95 »."""
    close = 15 * H
    e = _event(dt.RECLAIM, close, extreme="181.96", move=dt.UP)
    candles = [_k(close - H, "182.5", "183.40", "181.96", "182.4")]
    assert sf.fill(e, "long", D("181.80"), SOL_LEVELS, 2, candles) == {"refused": sf.STOP_PASSED, "stop": D("181.95")}
    assert sf.fill(e, "long", D("181.95"), SOL_LEVELS, 2, candles)["refused"] == sf.STOP_PASSED


def test_a_break_that_held_measures_its_two_candles():
    """SP-REQ-29, SP-REQ-26: BTC broke and held PMH at 17:00 over two candles, low $101,498, nothing above the price —
    stop $101,497, no target."""
    close = 17 * H
    e = _event(dt.BREAK_HOLD, close, coin="BTC", level=("PMH", "101608"), extreme="101498", move=dt.UP)
    candles = [_k(close - 2 * H, "101550", "101700", "101498", "101650"),
               _k(close - H, "101650", "101990", "101600", "101950")]
    levels = [{"name": "PMH", "price": "101608"}, {"name": "PDL", "price": "99000"}]
    assert sf.fill(e, "long", D("101950"), levels, 5, candles) == {"stop": D("101497"), "target": None}


def test_a_funding_flip_stops_at_the_nearest_level_against_the_side_or_refuses_without_one():
    """SP-REQ-27: HYPE flipped at 13:00, Long — stop PDL $30.430, target PDH $32.354. SP-REQ-30: TIA under all six
    levels, Long — `no_stop_level`; Short has its stop."""
    hype = _event(dt.FUNDING_FLIP, 13 * H, coin="HYPE", mean="-0.00002")
    levels = [{"name": "PDH", "price": "32.354"}, {"name": "PDL", "price": "30.430"},
              {"name": "PWL", "price": "28.100"}, {"name": "PWH", "price": "35.000"}]
    assert sf.fill(hype, "long", D("31.20"), levels, 2, []) == {"stop": D("30.430"), "target": D("32.354")}
    tia = _event(dt.FUNDING_FLIP, 13 * H, coin="TIA", mean="0.00002")
    six = [{"name": n, "price": p} for n, p in (("PDH", "6.1"), ("PDL", "5.8"), ("PWH", "6.5"), ("PWL", "5.7"),
                                                ("PMH", "7.2"), ("PML", "5.65"))]
    assert sf.fill(tia, "long", D("5.62"), six, 1, []) == {"refused": sf.NO_STOP_LEVEL}
    assert sf.fill(tia, "short", D("5.62"), six, 1, []) == {"stop": D("5.65"), "target": None}


def test_an_event_ends_at_the_close_that_undid_it_and_at_its_24_hours():
    """SP-REQ-33, AD-16 step 2: a sweep of PDL ends at the first later close back under the level — exact between that
    close and the run that rewrites `live.json`; alive until then; past 24 hours, at its close plus 24 hours."""
    close = 100 * H
    e = _event(dt.RECLAIM, close, extreme="181.96", move=dt.UP)
    candles = [_k(close - H, "182.5", "183.4", "181.96", "182.4"), _k(close, "182.4", "182.8", "182.1", "182.6"),
               _k(close + H, "182.6", "182.7", "181.7", "181.9")]
    assert sf.ended_at(e, candles, {}, close + H + 5 * 60_000) is None
    assert sf.ended_at(e, candles, {}, close + 2 * H + 5 * 60_000) == close + 2 * H
    assert sf.ended_at(e, candles[:1], {}, close + DAY) == close + DAY
    assert sf.end_text(close + 2 * H, close + 2 * H + 60_000) == "06:00 UTC"
    assert sf.end_text(close + 2 * H, close + 2 * H + DAY) == "Jan 5"


# -- the route, on the trader's AVAX ticket at Hyperliquid's double (mid $10.5) ------------------------------------------

def _daily(root, now_ms, low="9.0", high="12.0", yesterday=("10.2", "11.2")):
    """Seventy closed Daily candles: every day `low`–`high`, yesterday `yesterday` (PDL, PDH)."""
    today = now_ms // DAY
    rows = [_k(d * DAY, "10.5", high, low, "10.5") for d in range(today - 70, today)]
    rows[-1] = _k((today - 1) * DAY, "10.5", yesterday[1], yesterday[0], "10.5")
    daily_cache._save(root, "AVAX", from_day=today - 70, to_day=today, full_day=today, rows=rows)


def _spot(s, *, at=None, candles=(), kind=dt.RECLAIM, low="10.15", high="10.45", mean=None, live_too=True,
          move=dt.UP):
    """An event of AVAX at the close `at` (this hour's by default), its candle kept, written to the store and, unless
    said, to `live.json` as the run writes them."""
    root, now = s.root, s.now_ms()
    close = now // H * H if at is None else at
    e = _event(kind, close, coin="AVAX", level=("PDL", "10.2"), extreme=low if move == dt.UP else high,
               move=None if kind == dt.FUNDING_FLIP else move, mean=mean)
    store.write_events(root, [e])
    kept = [_k(close - H, "10.4", high, low, "10.3"), *candles]
    kept_candles._save(root, "AVAX", "1h", kept, close - 30 * DAY)
    if live_too:
        live.write(root, now // H * H, {"AVAX": {"id": e["id"], "kind": e["kind"], "close_ms": close}})
    return e


def _press(s, e, base=None, **more):
    rev = manual.revision(s.root, "AVAX") if base is None else base
    return s.desk.spotting_fill("AVAX", {"event_id": e["id"], "base": rev, **more})


def _levels(s):
    from openinterests.ideas.strategies import levels as lv
    return lv.key_levels((daily_cache._load(s.root, "AVAX") or {})["rows"], [], at_ms=s.now_ms())


@pytest.fixture
def sc(tmp_path, sdk_types):
    s = scene(tmp_path)
    _daily(s.root, s.now_ms())
    return s


def test_a_press_on_a_blank_ticket_writes_its_side_stop_and_target_nothing_else(sc):
    """AD-16: the blank ticket's side drawn (Long), the stop one step under the candle's low $10.15, the target the first
    key level over $10.5 (PDH $11.2); `kind` the ticket's Market as drawn, no entry, size, risk, leverage nor origin.
    The answer is the ticket's own save's: its revision, its panel drawn, the card's button hidden for that side."""
    e = _spot(sc)
    assert manual.draft(sc.root, "AVAX") is None
    status, out = _press(sc, e)
    assert status == 200 and out["ok"] is True and out["rev"] == manual.revision(sc.root, "AVAX")
    d = manual.draft(sc.root, "AVAX")
    want = min(D(x["price"]) for x in _levels(sc) if D(x["price"]) > D("10.5"))
    assert (D(d["stop"]), D(d["target"]), d["direction"], d["kind"]) == (D("10.149"), want, "long", "market")
    assert want == D("11.2")
    for k in ("entry", "size", "risk", "lev", "origin", "stop_from", "target_from"):
        assert not d.get(k), k
    #: THE BUTTON GONE ONCE SET (SP-REQ-69)
    assert 'data-spot="' + e["id"] + '"' in out["panel"] and "data-spotfill hidden" in out["panel"]
    assert "Place order" in out["panel"] or "Set a size" in out["panel"]
    #: NOTHING ON THE BOOK: no approval, no order written (SP-REQ-34)
    assert manual.live(sc.root, "AVAX", sc.tn.sc.service._approval_dir) is None


def test_a_press_on_a_kept_short_limit_writes_stop_and_target_only(sc):
    """SP-REQ-68, AD-16 « Fields written »: a kept Short limit draft with its entry: the press sets the Short's stop and
    target, its side, kind, entry, size and leverage as they were."""
    e = _spot(sc, low="10.15", high="10.62")
    manual.save_draft(sc.root, "AVAX", {"direction": "short", "kind": "limit", "entry": "10.6", "size": "3",
                                        "lev": "2"}, now_ms=sc.now_ms())
    before = manual.draft(sc.root, "AVAX")
    status, out = _press(sc, e)
    assert status == 200 and out["ok"] is True, out
    after = manual.draft(sc.root, "AVAX")
    #: the Short's stop one step over the candle's high; its target the first level under $10.5 (PDL $10.2)
    assert (D(after["stop"]), D(after["target"])) == (D("10.621"), D("10.2"))
    changed = {k for k in set(before) | set(after) if before.get(k) != after.get(k)}
    assert changed <= {"stop", "target", "rev", "at_ms", "page", "stop_from", "stop_opt", "stop_why", "target_from",
                       "target_opt", "target_why"}, changed
    for k in ("direction", "kind", "entry", "size", "lev"):
        assert after[k] == before[k]


def test_a_stale_revision_refuses_changed_and_writes_nothing(sc):
    e = _spot(sc)
    manual.save_draft(sc.root, "AVAX", {"direction": "long"}, now_ms=sc.now_ms())
    rev, before = manual.revision(sc.root, "AVAX"), manual.draft(sc.root, "AVAX")
    assert _press(sc, e, base=rev - 1) == (200, {"refused": "changed"})
    assert manual.draft(sc.root, "AVAX") == before and manual.revision(sc.root, "AVAX") == rev


def test_an_event_the_close_undid_refuses_ended_before_the_run_rewrites_live(sc):
    """SP-REQ-33 (AD-16, AD-21): the sweep at two closes ago, the last close back under PDL, `live.json` still naming
    it — `ended`, with its end; nothing written. The card then reads « Ended » with the button's place kept."""
    now = sc.now_ms()
    close = now // H * H - H
    e = _spot(sc, at=close, candles=[_k(close, "10.3", "10.35", "10.0", "10.1")])
    status, out = _press(sc, e)
    end = sf.end_text(close + H, now)
    assert (status, out) == (200, {"refused": "ended", "end": f"Ended {end}"})
    assert manual.draft(sc.root, "AVAX") is None
    view = sc.desk.asset_view("AVAX")
    assert f'<span class="spt">Ended {end}</span>' in view["panel"] and 'class="spb gap"' in view["panel"]
    assert "data-spotfill" not in view["panel"]


def _hl_candles(monkeypatch, rows, asked=None):
    """Hyperliquid's double for `candleSnapshot`: AVAX's 1h `rows` in its own shape, every span asked noted; `rows` an
    exception: raised."""
    from openinterests.market import hl_info

    def post(body, timeout=20):
        if asked is not None:
            asked.append(body)
        if isinstance(rows, Exception):
            raise rows
        req = body["req"]
        return [{"t": k["t"], "T": k["t"] + H - 1, "s": "AVAX", "i": "1h", "o": str(k["o"]), "h": str(k["h"]),
                 "l": str(k["l"]), "c": str(k["c"]), "v": str(k["v"]), "n": 1}
                for k in rows if req["startTime"] <= k["t"] <= req["endTime"]]
    monkeypatch.setattr(hl_info, "post_json", post)


def test_the_close_that_undid_the_event_is_read_at_the_press_before_the_run_keeps_it(sc, monkeypatch):
    """AD-16 step 2, AD-21 (review of 9a06df9a): the sweep at the close before last, the kept 1h file one hour short
    (spotting's run keeps it minutes after the close) — the last close, back under PDL, read from Hyperliquid at the
    press: `ended`, nothing written."""
    now = sc.now_ms()
    close = now // H * H - H
    e = _spot(sc, at=close)
    kept = kept_candles.stored(sc.root, "AVAX", "1h")
    asked = []
    _hl_candles(monkeypatch, kept + [_k(close, "10.3", "10.35", "10.0", "10.1")], asked)
    status, out = _press(sc, e)
    assert (status, out) == (200, {"refused": "ended", "end": f"Ended {sf.end_text(close + H, now)}"})
    assert asked and manual.draft(sc.root, "AVAX") is None


@pytest.mark.parametrize("why", ("unread", "not served yet"))
def test_a_close_that_cannot_be_read_fills_nothing(sc, monkeypatch, why):
    """Review of 9a06df9a: the last close neither kept nor read — never a fill on a blind judgement: « Not available »,
    nothing written, the button kept."""
    from openinterests.market import candles as cd
    close = sc.now_ms() // H * H - H
    e = _spot(sc, at=close)
    _hl_candles(monkeypatch, cd.Unavailable("down") if why == "unread" else kept_candles.stored(sc.root, "AVAX", "1h"))
    assert _press(sc, e) == (200, {"ok": False, "say": "Not available"})
    assert manual.draft(sc.root, "AVAX") is None


def test_the_close_is_read_from_the_pages_share_and_not_again_before_the_next_minute(sc, monkeypatch):
    """Security review of 8e09c3bc: the read a page's, spent from the pages' share (`orders.budget`) — the share spent,
    nothing read, nothing filled; a read that failed or found nothing, the coin not read again before the next minute."""
    from openinterests.market import candles as cd
    from openinterests.orders import budget as B
    close = sc.now_ms() // H * H - H
    e = _spot(sc, at=close)
    kept = kept_candles.stored(sc.root, "AVAX", "1h")
    asked = []
    _hl_candles(monkeypatch, kept + [_k(close, "10.3", "10.35", "10.0", "10.1")], asked)

    def spent(self, bodies, **k):
        raise B.Yielded(30)
    with monkeypatch.context() as m:
        m.setattr(B.Budget, "charge", spent)
        assert _press(sc, e) == (200, {"ok": False, "say": "Not available"})
    assert asked == [] and manual.draft(sc.root, "AVAX") is None
    #: THE SAME MINUTE: not read again, whatever the share now
    assert _press(sc, e) == (200, {"ok": False, "say": "Not available"}) and asked == []
    #: THE NEXT MINUTE: read, the close that undid it found
    sc.tn.sc.t = (sc.now_ms() // 60_000 + 1) * 60
    assert _press(sc, e)[1]["refused"] == "ended" and len(asked) == 1


def test_two_presses_on_one_coin_refresh_its_file_once_and_it_stays_readable(sc, monkeypatch):
    """Security review of 8e09c3bc: two accounts pressing on one coin at once — one read, the other finds the file
    brought; the file whole throughout. A file cut short reads as none, never a crash."""
    import gzip
    import threading
    import time
    from openinterests.market import hl_info
    close = sc.now_ms() // H * H - H
    _spot(sc, at=close)
    rows = kept_candles.stored(sc.root, "AVAX", "1h") + [_k(close, "10.3", "10.35", "10.0", "10.1")]
    asked = []
    _hl_candles(monkeypatch, rows, asked)
    served = hl_info.post_json

    def slow(body, timeout=20):
        time.sleep(0.2)
        return served(body, timeout)
    monkeypatch.setattr(hl_info, "post_json", slow)
    got = []
    threads = [threading.Thread(target=lambda: got.append(sc.desk._spot_hours(sc.root, "AVAX", sc.now_ms())))
               for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(asked) == 1 and len(got) == 2 and all(int(g[-1]["t"]) == close for g in got)
    assert int(kept_candles.stored(sc.root, "AVAX", "1h")[-1]["t"]) == close
    path = kept_candles._path(sc.root, "AVAX", "1h")
    path.write_bytes(gzip.compress(b'{"full_ms": 1, "rows": []}')[:-12])
    assert kept_candles.stored(sc.root, "AVAX", "1h") == []


def test_a_funding_flip_whose_24_hour_mean_is_not_kept_fills_nothing(sc):
    """Review of 9a06df9a: a funding flip judged on no 24-hour mean — nothing filled."""
    e = _spot(sc, kind=dt.FUNDING_FLIP, mean="0.00002")
    assert _press(sc, e) == (200, {"ok": False, "say": "Not available"})
    assert manual.draft(sc.root, "AVAX") is None


@pytest.mark.parametrize("side,entry,low,high,stop", (("long", "10.10", "10.15", "10.45", "$10.149"),
                                                     ("short", "10.90", "10.15", "10.62", "$10.621")))
def test_a_limit_s_stop_on_the_wrong_side_of_its_entry_refuses_stop_passed(sc, side, entry, low, high, stop):
    """Review of 9a06df9a: a kept Limit — a Long at $10.10 under the event's stop $10.149, a Short at $10.90 over its
    stop $10.621: the ticket's own rule (`manual.build`) would refuse that stop — `stop_passed`, nothing written."""
    e = _spot(sc, low=low, high=high, move=dt.UP if side == "long" else dt.DOWN)
    manual.save_draft(sc.root, "AVAX", {"direction": side, "kind": "limit", "entry": entry}, now_ms=sc.now_ms())
    before = manual.draft(sc.root, "AVAX")
    assert _press(sc, e) == (200, {"refused": "stop_passed", "say": f"Price passed the stop {stop}"})
    assert manual.draft(sc.root, "AVAX") == before


def test_a_blank_ticket_takes_the_side_its_button_says(sc):
    """Review of 9a06df9a: a sweep that turned down, a blank ticket — the button reads « Set Short stop & target » and
    its press writes a Short, never the Long a dead idea's default would give."""
    e = _spot(sc, low="10.15", high="10.62", move=dt.DOWN)
    panel = sc.desk.asset_view("AVAX")["panel"]
    assert 'data-side="short" data-spotfill>Set Short stop &amp; target<' in panel
    status, out = _press(sc, e, side="short", idea="dead-idea")
    assert status == 200 and out["ok"] is True, out
    d = manual.draft(sc.root, "AVAX")
    assert (d["direction"], D(d["stop"]), D(d["target"])) == ("short", D("10.621"), D("10.2"))


def test_the_button_is_back_once_the_draft_it_filled_is_gone(sc):
    """Review of 9a06df9a: a press, then the visit left (its draft dropped) — the blank ticket shows the button again,
    no « None above »."""
    e = _spot(sc)
    assert _press(sc, e, side="long")[1]["ok"] is True
    assert "data-spotfill hidden" in sc.desk.asset_view("AVAX")["panel"]
    manual.drop_draft(sc.root, "AVAX")
    panel = sc.desk.asset_view("AVAX")["panel"]
    assert 'data-side="long" data-spotfill>Set Long' in panel and "None above" not in panel


def test_a_passed_stop_refuses_with_its_one_line_and_writes_nothing(sc):
    """SP-REQ-31: the Short's stop one step over $10.45 is under the price $10.5."""
    e = _spot(sc)
    manual.save_draft(sc.root, "AVAX", {"direction": "short"}, now_ms=sc.now_ms())
    before = manual.draft(sc.root, "AVAX")
    assert _press(sc, e) == (200, {"refused": "stop_passed", "say": "Price passed the stop $10.451"})
    assert manual.draft(sc.root, "AVAX") == before


def _funding_kept(monkeypatch, rate):
    """The kept funding as `_spot_kept` reads it: every hour of the last three days paid at `rate`."""
    real = W.Desk._spot_kept

    def kept(self, root, coin, record, now_ms):
        candles, _funding, daily = real(self, root, coin, record, now_ms)
        last = int(now_ms) // H * H
        return candles, {"paid": {last - i * H: D(rate) for i in range(72)}, "in_force": {}}, daily
    monkeypatch.setattr(W.Desk, "_spot_kept", kept)


def test_a_funding_flip_with_no_level_under_the_price_refuses_no_stop_level(tmp_path, sdk_types, monkeypatch):
    """SP-REQ-30: every level over $10.5, a Long: « No previous high or low under $10.500 », nothing written."""
    s = scene(tmp_path)
    _daily(s.root, s.now_ms(), low="10.8", high="12.0", yesterday=("10.9", "11.5"))
    _funding_kept(monkeypatch, "0.00002")
    e = _spot(s, kind=dt.FUNDING_FLIP, mean="0.00002")
    #: A FUNDING FLIP HAS NO SIDE OF ITS OWN: the button the blank ticket's drawn side, Long
    assert 'data-side="long" data-spotfill>' in s.desk.asset_view("AVAX")["panel"]
    got = _press(s, e, side="long")
    assert got[0] == 200 and got[1]["refused"] == "no_stop_level"
    assert got[1]["say"].startswith("No previous high or low under $10.5")
    assert manual.draft(s.root, "AVAX") is None


#: CONTRACT `account_log_line` (arch-epic-spotting-notifications/contract.yaml): its keys; `direction` filled only
LOG_LINE_KEYS = {"t_ms", "event_id", "fate", "reason", "coin", "kind", "agrees", "msg_id", "position_open_ms",
                 "direction"}


def test_a_press_logs_filled_once_its_alert_left(sc):
    """AD-8: `filled` with the event, the coin, the ticket's side as `direction` and the time — its keys the contract's
    `account_log_line` (review of 9a06df9a: `side` is no key of it) — once the alert's own send is done."""
    e = _spot(sc)
    folder = af.account_root(sc.root, sc.desk._account())
    store.log(folder, {"t_ms": sc.now_ms(), "event_id": e["id"], "fate": "sent", "coin": "AVAX", "kind": e["kind"]})
    assert _press(sc, e)[1]["ok"] is True
    [filled] = [x for x in store.fates(folder, e["id"], sc.now_ms()) if x["fate"] == "filled"]
    assert set(filled) <= LOG_LINE_KEYS, set(filled) - LOG_LINE_KEYS
    assert (filled["coin"], filled["direction"], filled["t_ms"], filled["event_id"]) == (
        "AVAX", "long", sc.now_ms(), e["id"])


def test_a_press_before_an_alert_due_to_this_account_left_never_logs_first(sc, monkeypatch):
    e = _spot(sc)
    monkeypatch.setattr(W.Desk, "_spot_alert_due", lambda self, root, who, record: True)
    sc.tn.sc.t = (e["close_ms"] + 6 * 60_000) / 1000
    folder = af.account_root(sc.root, sc.desk._account())
    assert _press(sc, e)[1]["ok"] is True
    assert store.fates(folder, e["id"], sc.now_ms()) == []


def test_an_account_the_alert_never_reaches_logs_filled_at_once(sc):
    """Review of 9a06df9a: an account with no chat linked is never sent the alert — no fate would ever come: its press at
    :06 logs `filled` at once, never lost."""
    e = _spot(sc)
    sc.tn.sc.t = (e["close_ms"] + 6 * 60_000) / 1000
    folder = af.account_root(sc.root, sc.desk._account())
    assert _press(sc, e)[1]["ok"] is True
    assert [x["fate"] for x in store.fates(folder, e["id"], sc.now_ms())] == ["filled"]


def test_the_alert_is_due_only_where_the_run_sends_it(sc, monkeypatch):
    """The run's own tests (`run._send`): Mainnet with its bot, the account checked, its alerts on, a chat, the coin
    watched — a chat missing, not due."""
    from openinterests.app import watchlist as wl
    from openinterests.execution import network
    from openinterests.spotting import link, live as lv, send as sd
    e = _spot(sc)
    who = sc.desk._account()
    monkeypatch.setattr(network, "current", lambda: network.MAINNET)
    monkeypatch.setenv(sd.TOKEN_ENV, "t")
    monkeypatch.setattr(lv, "checked", lambda root, address: True)
    monkeypatch.setattr(link, "on", lambda doc, followed=False: True)
    monkeypatch.setattr(link, "since", lambda doc: 0)
    monkeypatch.setattr(wl, "load", lambda root: {"coins": ["AVAX"]})
    monkeypatch.setattr(sd, "chat_of", lambda *a, **k: None)
    assert sc.desk._spot_alert_due(sc.root, who, e) is False
    monkeypatch.setattr(sd, "chat_of", lambda *a, **k: 42)
    assert sc.desk._spot_alert_due(sc.root, who, e) is True
    monkeypatch.setattr(wl, "load", lambda root: {"coins": ["SOL"]})
    assert sc.desk._spot_alert_due(sc.root, who, e) is False


def test_a_filled_line_not_written_never_turns_the_saved_ticket_into_a_refusal(sc, monkeypatch):
    """Review of 9a06df9a: the draft saved, `store.log` failing — the route answers what `prepare` answered, its rev."""
    e = _spot(sc)
    folder = af.account_root(sc.root, sc.desk._account())
    store.log(folder, {"t_ms": sc.now_ms(), "event_id": e["id"], "fate": "sent", "coin": "AVAX", "kind": e["kind"]})

    def broken(*a, **k):
        raise OSError("disk full")
    monkeypatch.setattr(store, "log", broken)
    status, out = _press(sc, e)
    assert status == 200 and out["ok"] is True and out["rev"] == manual.revision(sc.root, "AVAX")
    assert D(manual.draft(sc.root, "AVAX")["stop"]) == D("10.149")


def test_the_link_s_open_is_logged_whatever_the_page_draws(sc):
    """AD-17, review of 9a06df9a: `?spot=` naming an alert sent to this account, a newer event live on the coin — the
    card shows the newer one, `opened` is logged for the alert's event, once."""
    old = _spot(sc, at=sc.now_ms() // H * H - H)
    folder = af.account_root(sc.root, sc.desk._account())
    store.log(folder, {"t_ms": sc.now_ms(), "event_id": old["id"], "fate": "sent", "coin": "AVAX", "kind": old["kind"]})
    newer = _spot(sc, low="10.16")
    assert newer["id"] != old["id"]
    for _ in range(2):
        with W.spot_link(old["id"]):
            sc.desk.shown_view("AVAX")
    assert [x["fate"] for x in store.fates(folder, old["id"], sc.now_ms())] == ["sent", "opened"]


def test_the_card_says_the_live_event_and_the_ticket_s_side(sc):
    """SP-REQ-24, SP-REQ-25: the line and its close time, « Set Long stop & target »; a Short ticket's « Set Short… »."""
    e = _spot(sc)
    panel = sc.desk.asset_view("AVAX")["panel"]
    t = text(panel)
    from openinterests.spotting import texts
    assert f"AVAX {texts.close_time(e['close_ms'])} UTC Swept PDL $10.200 Set Long stop & target Long Short" in t
    assert "Set Long stop & target" in t and t.index("Set Long stop & target") < t.index("Long Short")
    manual.save_draft(sc.root, "AVAX", {"direction": "short"}, now_ms=sc.now_ms())
    assert "Set Short stop & target" in text(sc.desk.asset_view("AVAX")["panel"])


def test_no_card_without_a_live_event_and_an_ended_one_by_its_link(sc):
    """AD-21: nothing live, no card; `?spot=` naming an event no longer live, ended at the close that undid it, no button
    nor text in its place; its end not known from the closes kept, no card — never the view's own time (review of
    9a06df9a: « Ended » with the minute of the view)."""
    now = sc.now_ms()
    close = now // H * H - H
    e = _spot(sc, at=close, live_too=False)
    assert "spc" not in sc.desk.asset_view("AVAX")["panel"]
    with W.spot_link(e["id"]):
        assert "spc" not in sc.desk.asset_view("AVAX")["panel"]
    e = _spot(sc, at=close, live_too=False, candles=[_k(close, "10.3", "10.35", "10.0", "10.1")])
    with W.spot_link(e["id"]):
        panel = sc.desk.asset_view("AVAX")["panel"]
    assert f"Ended {sf.end_text(close + H, now)}" in text(panel)
    assert "data-spotfill" not in panel and "gap" not in panel


# -- the target rule (AD-16) ----------------------------------------------------------------------------------------------

def _ticket(s, who, draft):
    with af.account(who):
        manual.save_draft(s.root, "AVAX", draft, now_ms=s.now_ms())
    with af.serving(who):
        st = s.desk.asset("AVAX")
        return st, asset_page.prepare_panel(st)


def test_another_account_s_ticket_with_a_stop_and_no_target_is_sized_on_the_stop_with_no_rr_row(sc, monkeypatch):
    """AD-16's target rule, SP-REQ-32 (Vincent, 2026-12-17, `spot-manual-no-target`): an account that is not the
    trader's, its ticket not signed, a stop and no target — sized from the Profile's max loss, no RR row."""
    from tests.profile_scene import set_profile
    monkeypatch.setenv(R.MODE_ENV, R.SESSION)
    with af.account(OTHER):
        set_profile(sc.root, "10000", risk=("usd", "50"))
    with af.serving(OTHER):
        assert sc.desk._signed() is False and not R.is_trader(OTHER, sc.root)
    st, panel = _ticket(sc, OTHER, {"direction": "long", "kind": "market", "stop": "10"})
    assert st["figures"] and st["figures"]["qty"], st
    assert D(st["figures"]["qty"]) * D("0.5") <= D(50)
    assert ">RR<" not in panel and "Funding" in panel


def test_the_trader_s_ticket_gives_no_figures_without_its_target_as_served(sc):
    st, panel = _ticket(sc, None, {"direction": "long", "kind": "market", "stop": "10"})
    assert st["figures"] is None
    assert ">RR<" in panel


def test_the_route_is_the_account_s_own_and_on_the_signed_path():
    assert W.ROUTES[("POST", W.SPOTTING_FILL_PATH)] == R.OWN
    assert W.SPOTTING_FILL_PATH in W.SIGNED_ROUTES and W.SPOTTING_FILL_PATH in W.PAGE_ROUTES
    assert json.dumps(W.SPOTTING_FILL_PATH) == '"/api/asset/spotting-fill"'
