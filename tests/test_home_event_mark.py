"""THE EVENT ON THE HOME'S WATCHLIST (epic-spotting-notifications, story 7.6; screens `home-event-1280`, `home-event-400`
validated by Vincent on 2026-12-16, reviews e39426f9: « oui je valide? Laisse les emojis »):

- SP-UJ-5: Dec 16 15:03, the operator's watchlist BTC, ETH, SOL, HYPE; SOL swept at 15:00, HYPE's funding flipped at
  13:00 (the latest of two), ETH's ended Dec 15: « SOL 🧹 15:00 », « HYPE 🔄 13:00 », ETH and BTC unmarked, each mark
  named for screen readers (SP-REQ-70 to SP-REQ-72);
- quiet or held, no mark (SP-REQ-74); a second account before S4, none; the operator with no chat or spotting off,
  marked (SP-REQ-75);
- the watchlist's funding is the asset page header's APR (SP-REQ-73);
- the marks ride in `/api/home/part`'s one response, read from files (AD-21).
In a browser: `tests/test_home_journey.py`."""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone

import pytest

from openinterests.account import files as af
from openinterests.app import asset_page, columns, home_page
from openinterests.spotting import counters as ct
from openinterests.spotting import detect as dt
from openinterests.spotting import limits as lm
from openinterests.spotting import live as lv
from openinterests.spotting import store
from tests import home_scene as S

H, MIN = dt.H, 60_000
NOW = int(datetime(2026, 12, 16, 15, 3, tzinfo=timezone.utc).timestamp() * 1000)
CLOSE = NOW // H * H
OP, OTHER = "0x" + "2e" * 20, "0x" + "cd" * 20
WATCH = ["BTC", "ETH", "SOL", "HYPE"]


@pytest.fixture(autouse=True)
def _network(monkeypatch):
    monkeypatch.setenv("OI_NETWORK", "mainnet")


def _event(coin, kind, close_ms, level=None, mean=None):
    names = [level] if level else []
    return {"id": dt.event_id(coin, kind, names, close_ms), "coin": coin, "kind": kind,
            "levels": [{"name": level, "price": "181.98"}] if level else [], "close_ms": close_ms, "close": "183.2",
            "extreme": None, "move": None, "mean_rate": mean, "bridged_hour_ms": None}


def scene(root):
    """The run's files at 15:03: the events written, `live.json` of the 15:00 close, the operator followed."""
    sol = _event("SOL", dt.RECLAIM, CLOSE, "PDL")
    hype = _event("HYPE", dt.FUNDING_FLIP, CLOSE - 2 * H, mean="0.000012")
    eth = _event("ETH", dt.RECLAIM, CLOSE - 26 * H, "PDH")
    store.write_events(root, [_event("HYPE", dt.RECLAIM, CLOSE - 6 * H, "PDL"), hype, sol, eth])
    #: ETH'S ENTRY KEPT BY A FILE PAST ITS LIFE: dropped by the reader all the same
    lv.write(root, CLOSE, {c: {"id": e["id"], "kind": e["kind"], "close_ms": e["close_ms"]}
                           for c, e in (("SOL", sol), ("HYPE", hype), ("ETH", eth))})
    lm.note_followed(root, OP)
    return af.account_root(root, OP)


def _rows(html):
    return {re.search(r'data-coin="([^"]+)"', r).group(1): r for r in html.split('<div class="hwr"')[1:]}


def _part(root, address, folder, now=NOW):
    marks = lv.marks(root, address, folder, WATCH, now)
    return home_page.part(S.rows(), columns.default(), {"coins": WATCH, "tf": "24h"}, cats=True, late=False,
                          marks=marks)["watch"]["html"]


def test_the_operator_s_watched_markets_carry_their_latest_live_event(tmp_path):
    """SP-REQ-70, SP-REQ-71, SP-REQ-72 (SP-UJ-5); the emoji from `texts.EMOJI`, the time from `texts.close_time`."""
    html = _part(tmp_path, OP, scene(tmp_path))
    rows = _rows(html)
    assert list(rows) == WATCH
    ev = lambda r: re.findall(r'<button type="button" class="hev" data-say="([^"]+)" aria-label="([^"]+)">'     # noqa: E731
                              r'<span data-emoji-kept>([^<]+)</span>([^<]+)</button>', r)
    #: ITS NAME IN THE PAGE'S WORDS (framing 107): « Prev day Low », never « PDL »
    assert ev(rows["SOL"]) == [("Swept Prev day Low", "Swept Prev day Low, 15:00", "🧹", "15:00")]
    assert ev(rows["HYPE"]) == [("Funding flipped positive", "Funding flipped positive, 13:00", "🔄", "13:00")]
    assert not ev(rows["BTC"]) and not ev(rows["ETH"])
    #: NOTHING ELSE ON THE HOME FOR SPOTTING: no banner, block or dot
    assert html.count("data-emoji-kept") == 2 and "banner" not in html and "dot" not in html


def test_a_late_capture_keeps_the_event_beside_its_name(tmp_path):
    """An event is no figure of the capture: it stays while the figures' places are blurred."""
    scene(tmp_path)
    marks = {"SOL": ("🧹", "15:00", "Swept PDL")}
    html = home_page.watch_block(S.rows(), WATCH, "24h", late=True, marks=marks)
    assert "🧹" in _rows(html)["SOL"]


@pytest.mark.parametrize("day", ("quiet", "held"))
def test_no_mark_while_spotting_is_quiet_or_held(tmp_path, day):
    """SP-REQ-74: quiet (a read of the day reached a limit) or held (a limit in force, no read for 15 minutes)."""
    folder = scene(tmp_path)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "profile.json").write_text(json.dumps({
        "allocated_usd": "10000", "spotting": {"limits": [{"at_ms": CLOSE - 10 * H, "day_loss_pct": "2"}]}}))
    if day == "quiet":
        ct.write(folder, {"t_ms": NOW - 5 * MIN, "ok": True, "day": "2026-12-16", "trades": 2,
                          "day_pnl_usd": "-300", "day_loss_pct": "3.00", "reached": ct.DAY_LOSS,
                          "limits_effective": {"day_loss_pct": "2"}})
    else:
        ct.write(folder, {"t_ms": NOW - 20 * MIN, "ok": True, "day": "2026-12-16", "trades": 0,
                          "day_pnl_usd": "0", "day_loss_pct": "0.00", "reached": None,
                          "limits_effective": {"day_loss_pct": "2"}})
    assert ct.state(folder, NOW) == day
    assert lv.marks(tmp_path, OP, folder, WATCH, NOW) == {}
    assert "hev" not in _part(tmp_path, OP, folder)


def test_an_account_not_checked_has_no_mark(tmp_path):
    """SP-REQ-75 (AD-1): before S4, a second account watching SOL has no mark on its Home."""
    scene(tmp_path)
    assert lv.marks(tmp_path, OTHER, af.account_root(tmp_path, OTHER), ["SOL"], NOW) == {}
    assert "hev" not in _part(tmp_path, OTHER, af.account_root(tmp_path, OTHER))


def test_the_operator_s_marks_show_with_no_chat_linked_and_with_spotting_off(tmp_path, monkeypatch):
    """SP-REQ-75: the mark shown whatever the chat and the alert switch."""
    folder = scene(tmp_path)
    folder.mkdir(parents=True, exist_ok=True)
    monkeypatch.delenv("OI_TG_CHAT_AGENT", raising=False)
    (folder / "profile.json").write_text(json.dumps({"spotting": {"on": False}}))
    assert set(lv.marks(tmp_path, OP, folder, WATCH, NOW)) == {"SOL", "HYPE"}


def test_a_missed_run_leaves_no_row_marked(tmp_path):
    """AD-21 missed run, at the Home: `live.json` of 15:00 read at 17:03."""
    folder = scene(tmp_path)
    assert lv.marks(tmp_path, OP, folder, WATCH, NOW + 2 * H) == {}


def test_each_row_s_funding_is_the_asset_page_header_s_apr(tmp_path):
    """SP-REQ-73: « APR 10.5% », the header's own figure for each market of the capture."""
    table = S.rows()
    coins = [c for c in table if table[c].get("funding") is not None][:60] + WATCH
    html = home_page.watch_block(table, coins, "24h")
    rows = _rows(html)
    for coin in coins:
        #: the asset page's own APR, Market data's Funding row since framing 106 (the header the rate alone)
        apr = asset_page.funding_text(table[coin]["funding"])[1]
        cell = re.search(r'<span class="wf" role="cell">(.*?)</span>(?=</div>)', rows[coin]).group(1)
        assert re.sub(r"<[^>]+>", "", cell) == f"APR {apr}", coin


def test_the_marks_ride_in_the_home_part_s_one_response(desk_scene_marks):
    """AD-21: the Desk's `/api/home/part` carries the operator's marks; another account's carries none."""
    from tests.test_account_routes import A, B, GET, W, _call
    s = desk_scene_marks
    a = json.loads(_call(s.port, GET, W.HOME_PART_PATH, cookie=s.cookies["A"])[1])["watch"]["html"]
    b = json.loads(_call(s.port, GET, W.HOME_PART_PATH, cookie=s.cookies["B"])[1])["watch"]["html"]
    assert 'data-say="Swept Prev day High"' in a and "🧹" in a
    assert 'data-coin="BTC"' in b and "hev" not in b
    assert A != B


@pytest.fixture
def desk_scene_marks(desk_scene):
    """Both accounts watch BTC; A is the account spotting follows; BTC swept at the desk's last close."""
    from openinterests.app import watchlist
    from tests.test_account_routes import A, B
    s = desk_scene
    root = s.tn.sc.root
    for who in (A, B):
        with af.account(who):
            watchlist.star(root, "BTC", True, base=None, at_ms=1)
    close = int(s.tn.sc.service.web.clock() * 1000) // H * H
    e = _event("BTC", dt.RECLAIM, close, "PDH")
    store.write_events(root, [e])
    lv.write(root, close, {"BTC": {"id": e["id"], "kind": e["kind"], "close_ms": close}})
    lm.note_followed(root, A)
    return s


from tests.test_account_routes import desk_scene  # noqa: E402,F401
from tests.test_wiring_frontier import sdk_types  # noqa: E402,F401
