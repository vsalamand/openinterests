"""QUIET AT THE LIMITS ON SCREEN (epic-spotting-notifications, S3; mock-ups of framing 95-spotting-notifications,
COPY.md §3, §4; drawn by framing 107): Portfolio › Risk's « Today » from the reads — the amount, the limit, what is
left or « Reached », the raise « From 00:00 UTC »; the held figures with their time, a day not read « N/A »; the banner, quiet or held, to the account spotting follows only, never the Home."""
from __future__ import annotations

import json
import re
from decimal import Decimal as D

import pytest

from openinterests.account import files as af
from openinterests.app import limits_view as lv
from openinterests.app import profile_page as pp
from openinterests.spotting import counters as ct
from openinterests.spotting import limits as lm
from tests.test_spotting_counters import ADDR, DAY, H, MIN

OTHER = "0x" + "cd" * 20
FIG = dict(alloc=D("10000"), dd=D(20), risk={"mode": "usd", "value": D(50)}, account=D("10144.50"), free=D("9732.50"))


def _scene(tmp_path, *, lines=(), limits=None, followed=ADDR):
    folder = af.account_root(tmp_path, ADDR, "mainnet")
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "profile.json").write_text(json.dumps({
        "allocated_usd": "10000", "allocated_history": [{"at_ms": DAY - 30 * H, "usd": "10000"}],
        "spotting": {"limits": limits or [{"at_ms": DAY - H, "day_loss_pct": "2", "trades_per_day": 5}]}}))
    for x in lines:
        ct.write(folder, x)
    lm.note_followed(tmp_path, followed)
    return folder


def _read(t, pnl, pct, trades, reached=None, realized=None, opened=None):
    return {"t_ms": t, "ok": True, "day": "2026-12-17", "day_pnl_usd": pnl, "day_loss_pct": pct, "trades": trades,
            "realized_usd": realized, "open_usd": opened, "reached": reached,
            "limits_effective": {"day_loss_pct": "2", "trades_per_day": 5}}


def _risk(tmp_path, at, monkeypatch):
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    v = lv.view_of(tmp_path, ADDR, at)
    with af.account(ADDR):
        return pp.risk_page(**FIG, limits={"view": v, "latest": D("10000")})


def _today(html):
    """The two day limits' words, `{name: words}`, tags out: what the user reads on Risk's « Today »."""
    out = {}
    for part in html.split('<section class="rklim')[1:]:
        body = part[part.index(">") + 1:part.index("</section>")]
        words = " ".join(re.sub(r"<[^>]+>", " ", re.sub(r"<button.*?</button>", " ", body, flags=re.S)).split())
        name = next(n for n in (lv.LOSS, lv.TRADES) if words.startswith(n))
        out[name] = words[len(name):].strip()
    return out


def _bars(html):
    return re.findall(r'<div class="rkbar" role="img" aria-label="([^"]+)"', html)


def test_what_is_left_today_is_said_beside_the_limit(tmp_path, monkeypatch):
    """Framing 107 (« Risk montre d'abord où tu en es aujourd'hui »): the amount and its share of the capital, the limit,
    its two parts, what is left; exact, from the last read."""
    _scene(tmp_path, lines=[_read(DAY + 11 * H, "-163.40", "1.63", 2, None, "-60.10", "-103.30")])
    html = _risk(tmp_path, DAY + 11 * H + 5 * MIN, monkeypatch)
    assert _today(html) == {lv.LOSS: "−$163.40 1.63% Limit 2% $200.00 Realized −$60.10 Open −$103.30 Left $36.60",
                            lv.TRADES: "2 Limit 5 Left 3"}
    assert _bars(html) == ["82% of the limit", "40% of the limit"]
    assert "Reached" not in html and 'class="rkal"' not in html


def test_a_gain_has_no_share_and_leaves_the_whole_limit(tmp_path, monkeypatch):
    _scene(tmp_path, lines=[_read(DAY + 11 * H, "40.00", "0.00", 0, None, "0.00", "40.00")])
    html = _risk(tmp_path, DAY + 11 * H + 5 * MIN, monkeypatch)
    assert _today(html)[lv.LOSS] == "$40.00 Limit 2% $200.00 Realized $0.00 Open $40.00 Left $200.00"
    assert _bars(html) == ["0% of the limit", "0% of the limit"]


def test_the_limit_reached_says_its_hour_in_place_of_what_is_left(tmp_path, monkeypatch):
    _scene(tmp_path, lines=[_read(DAY + 11 * H + 20 * MIN, "-215.00", "2.15", 1, ct.DAY_LOSS, "-120.00", "-95.00")])
    html = _risk(tmp_path, DAY + 11 * H + 25 * MIN, monkeypatch)
    #: OVER THE LIMIT: the true amount, the bar full, never a negative « Left »
    assert _today(html) == {
        lv.LOSS: "−$215.00 2.15% Limit 2% $200.00 Realized −$120.00 Open −$95.00 Reached 11:20 UTC",
        lv.TRADES: "1 Limit 5 Left 4"}
    assert _bars(html)[0] == "100% of the limit" and html.count('class="rklim hit"') == 1
    assert "No alerts until 00:00 UTC" in html.split('class="rkal"')[1].split("</div>")[0]


def test_the_trades_limit_reached_marks_its_own_block(tmp_path, monkeypatch):
    _scene(tmp_path, lines=[_read(DAY + 14 * H, "-16.40", "0.16", 5, ct.TRADES, "-6.10", "-10.30")])
    html = _risk(tmp_path, DAY + 14 * H + MIN, monkeypatch)
    assert _today(html)[lv.TRADES] == "5 Limit 5 Reached 14:00 UTC" and "Left $183.60" in _today(html)[lv.LOSS]
    assert "<i>Trades per day</i>" in html


@pytest.mark.parametrize("reads, loss, trades", [
    #: TRADES FIRST, THEN THE LOSS: the day's record names the trades alone; the loss is over its own limit, without an hour
    ([(10, "-50.00", 5, ct.TRADES), (12, "-215.00", 5, ct.DAY_LOSS)], "Reached", "Reached 10:00 UTC"),
    #: THE LOSS FIRST, THEN THE TRADES
    ([(10, "-215.00", 2, ct.DAY_LOSS), (12, "-230.00", 6, ct.DAY_LOSS)], "Reached 10:00 UTC", "Reached"),
    #: BOTH IN ONE READ: `counters.judge` names the loss
    ([(11, "-215.00", 5, ct.DAY_LOSS)], "Reached 11:00 UTC", "Reached"),
    #: AT ITS LIMIT, NOT YET JUDGED (lowered since the read): reached all the same
    ([(12, "-200.00", 1, None)], "Reached", "Left 4")])
def test_each_limit_is_reached_by_its_own_figures_never_with_the_other_s_hour(tmp_path, monkeypatch, reads, loss, trades):
    _scene(tmp_path, lines=[_read(DAY + h * H, pnl, "1.00", n, hit, pnl, "0.00") for h, pnl, n, hit in reads])
    html = _risk(tmp_path, DAY + reads[-1][0] * H + MIN, monkeypatch)
    got = _today(html)
    assert got[lv.LOSS].endswith("Open $0.00 " + loss) and got[lv.TRADES].endswith("Limit 5 " + trades)
    assert html.count('class="rklim hit"') == 2 - trades.startswith("Left")


def test_the_share_is_on_the_capital_of_the_limit_beside_it(tmp_path, monkeypatch):
    """The capital lowered after the last read: the read's own share, on the former capital, would contradict the bar."""
    folder = _scene(tmp_path, lines=[_read(DAY + 11 * H, "-50.00", "0.50", 1, None, "-50.00", "0.00")])
    doc = json.loads((folder / "profile.json").read_text())
    doc["allocated_history"].append({"at_ms": DAY + 11 * H + MIN, "usd": "5000"})
    (folder / "profile.json").write_text(json.dumps(dict(doc, allocated_usd="5000")))
    html = _risk(tmp_path, DAY + 11 * H + 2 * MIN, monkeypatch)
    assert _today(html)[lv.LOSS] == "−$50.00 1.00% Limit 2% $100.00 Realized −$50.00 Open $0.00 Left $50.00"
    assert _bars(html)[0] == "50% of the limit"


def test_reached_is_said_by_the_rule_that_quiets_the_alerts(tmp_path, monkeypatch):
    """A small capital: 10% of $50.33 shows as $5.03, and a $5.03 loss is 9.99%. The alerts go on, so nothing is reached."""
    folder = _scene(tmp_path, lines=[_read(DAY + 11 * H, "-5.03", "9.99", 1, None, "-5.03", "0.00")])
    doc = json.loads((folder / "profile.json").read_text())
    doc["allocated_history"].append({"at_ms": DAY + H, "usd": "50.33"})
    (folder / "profile.json").write_text(json.dumps(dict(doc, allocated_usd="50.33")))
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    v = lv.view_of(tmp_path, ADDR, DAY + 11 * H + MIN)
    v["limits"] = dict(v["limits"], day_loss_pct=D("10"))
    got = lv.figures(v)[0]
    assert (got["share"], got["reached"], got["left"]) == ("9.99%", "", "$0.00")


def test_a_raise_waits_for_00_00_beside_the_limit_in_force(tmp_path, monkeypatch):
    hist = [{"at_ms": DAY - H, "day_loss_pct": "2", "trades_per_day": 5},
            {"at_ms": DAY + 12 * H, "day_loss_pct": "3", "trades_per_day": None}]
    _scene(tmp_path, limits=hist, lines=[_read(DAY + 13 * H, "-10.00", "0.10", 1, None, "-10.00", "0.00")])
    got = _today(_risk(tmp_path, DAY + 13 * H, monkeypatch))
    assert "Limit 2% $200.00" in got[lv.LOSS] and "From 00:00 UTC 3% $300.00" in got[lv.LOSS]
    assert got[lv.TRADES] == "1 Limit 5 From 00:00 UTC Off Left 4"


def test_held_says_the_last_read_s_time_and_the_line_its_cause(tmp_path, monkeypatch):
    _scene(tmp_path, lines=[_read(DAY + 11 * H + 20 * MIN, "-12.40", "0.12", 1, None, "0.00", "-12.40")])
    html = _risk(tmp_path, DAY + 11 * H + 36 * MIN, monkeypatch)
    got = _today(html)
    assert "11:20 UTC" in got[lv.LOSS] and "11:20 UTC" in got[lv.TRADES]
    line = html.split('class="rkal"')[1].split("</div>")[0]
    assert "No alerts since 11:35 UTC" in line and "be checked" in line and "Retrying" in line
    #: AN ACCOUNT WITH NOTIFICATIONS: the line opens them
    v = lv.view_of(tmp_path, ADDR, DAY + 11 * H + 36 * MIN)
    assert 'href="profile/notifications/"' in lv.line(v, notifications=True)
    assert "href" not in lv.line(v)


def test_an_old_read_says_its_time_even_once_a_limit_is_reached(tmp_path, monkeypatch):
    """Reached, the state stays « quiet » whatever the reads become: the trades counted at 11:20 are not 18:00's."""
    _scene(tmp_path, lines=[_read(DAY + 11 * H + 20 * MIN, "-215.00", "2.15", 1, ct.DAY_LOSS, "-120.00", "-95.00")])
    assert "11:20 UTC" in _today(_risk(tmp_path, DAY + 18 * H, monkeypatch))[lv.TRADES]


def test_a_day_not_read_is_never_a_zero_nor_a_limit_left(tmp_path, monkeypatch):
    """UNKNOWN is never FLAT: no successful read today, or no limit so no read at all."""
    failed = {"t_ms": DAY + MIN, "ok": False, "day": "2026-12-17", "why": "positions unread"}
    _scene(tmp_path, lines=[failed])
    html = _risk(tmp_path, DAY + 2 * MIN, monkeypatch)
    assert _today(html) == {lv.LOSS: "N/A Limit 2% $200.00", lv.TRADES: "N/A Limit 5"} and _bars(html) == []


def test_no_limit_set_shows_off_and_no_line(tmp_path, monkeypatch):
    _scene(tmp_path, limits=[{"at_ms": DAY - H, "day_loss_pct": None, "trades_per_day": None}])
    html = _risk(tmp_path, DAY + 12 * H, monkeypatch)
    assert _today(html) == {lv.LOSS: "N/A Off", lv.TRADES: "N/A Off"} and 'class="rkal"' not in html


def test_another_account_sees_its_own_limits_never_the_followed_one_s(tmp_path, monkeypatch):
    """Story 7.4 (SP-REQ-37, SP-REQ-76): every account its own two cards and banner, from its own counters."""
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    _scene(tmp_path, lines=[_read(DAY + 11 * H, "-215.00", "2.15", 1, ct.DAY_LOSS, "-120.00", "-95.00")])
    v = lv.view_of(tmp_path, OTHER, DAY + 12 * H)
    assert v["state"] == ct.ACTIVE and v["limits"] == {} and v["reached"] is None
    assert lv.for_page(tmp_path, OTHER, DAY + 12 * H) == "" and lv.view_of(tmp_path, None, DAY) is None
    assert "No alerts until 00:00 UTC" in lv.for_page(tmp_path, ADDR, DAY + 12 * H)


def test_the_asset_page_draws_the_view_s_banner_and_the_home_has_none():
    from pathlib import Path

    from openinterests.app import asset_page
    assert "spotBan(j.spotting)" in asset_page.SCRIPT
    home = Path(__file__).resolve().parents[1] / "src" / "openinterests" / "app"
    assert not any("limits_view" in p.read_text() for p in home.glob("home*.py"))
