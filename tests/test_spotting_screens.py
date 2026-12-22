"""QUIET AT THE LIMITS ON SCREEN (epic-spotting-notifications, S3; mock-ups of framing 95-spotting-notifications,
COPY.md §3, §4): Portfolio › Risk's two limit cards from the reads — SP-UJ-3's « 2% · $200.00 », « −$215.00 · 2.15% »
and its ⓘ « Realized −$120.00 · Open −$95.00 », « Reached », the raise « From 00:00 UTC · 3% · $300.00 »; the held
figures with their time; the banner, quiet or held, to the account spotting follows only, never the Home."""
from __future__ import annotations

import json
from decimal import Decimal as D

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


def test_risk_shows_sp_uj_3_reached_its_info_and_the_quiet_banner(tmp_path, monkeypatch):
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    _scene(tmp_path, lines=[_read(DAY + 11 * H + 20 * MIN, "-215.00", "2.15", 1, ct.DAY_LOSS, "-120.00", "-95.00")])
    html = _risk(tmp_path, DAY + 12 * H, monkeypatch)
    assert "2% · $200.00" in html and "−$215.00 · 2.15%" in html and "Reached 11:20 UTC" in html
    assert 'data-tip="Realized −$120.00 · Open −$95.00"' in html
    assert '<div class="dlbar hot"><i style="width:100.0%"></i></div>' in html
    assert "1 today" in html and '<div class="dlbar"><i style="width:20.0%"></i></div>' in html
    assert ('<a class="oiban" role="status" href="portfolio/risk/"><span>No alerts until 00:00 UTC · Daily loss limit'
            '</span>') in html
    #: THE DESKTOP'S CARDS BEFORE THE SIZE OF A TRADE, THE PHONE'S AFTER ITS SETTINGS
    with af.account(ADDR):
        ex = {"coin": "BTC", "vol": D("0.031"), "loss": D(50), "by_loss": D(1613), "by_day": D(1351),
              "capital": D(10000), "value": D(1351)}
        withex = pp.risk_page(**FIG, example=ex, limits={"view": lv.view_of(tmp_path, ADDR, DAY + 12 * H)})
    assert withex.index('class="rkgrid rkdl"') < withex.index('class="pcard rksz"')
    rkp = html[html.index('<div class="rkp">'):]
    assert rkp.index("Trading capital") < rkp.index("rkdlp")


def test_a_raise_waits_for_00_00_on_its_own_row(tmp_path, monkeypatch):
    hist = [{"at_ms": DAY - H, "day_loss_pct": "2", "trades_per_day": 5},
            {"at_ms": DAY + 12 * H, "day_loss_pct": "3", "trades_per_day": 5}]
    _scene(tmp_path, limits=hist,
           lines=[_read(DAY + 11 * H, "-215.00", "2.15", 1, ct.DAY_LOSS, "-120.00", "-95.00")])
    html = _risk(tmp_path, DAY + 13 * H, monkeypatch)
    assert "2% · $200.00" in html and "From 00:00 UTC" in html and "3% · $300.00" in html


def test_held_says_the_last_read_s_time_and_the_banner_its_cause(tmp_path, monkeypatch):
    _scene(tmp_path, lines=[_read(DAY + 11 * H + 20 * MIN, "-12.40", "0.12", 1, None, "0.00", "-12.40")])
    html = _risk(tmp_path, DAY + 11 * H + 36 * MIN, monkeypatch)
    assert "−$12.40 · 0.12% · 11:20 UTC" in html and "1 today · 11:20 UTC" in html
    assert ('<span class="two">No alerts since 11:35 UTC<small>Limits can&#x27;t be checked · retrying</small>' in html
            or "<span class=\"two\">No alerts since 11:35 UTC<small>Limits can't be checked · retrying</small>" in html)
    assert 'href="portfolio/risk/"' in html     # `risk_page` called without its Notifications flag


def test_no_limit_set_shows_off_and_no_banner(tmp_path, monkeypatch):
    _scene(tmp_path, limits=[{"at_ms": DAY - H, "day_loss_pct": None, "trades_per_day": None}])
    html = _risk(tmp_path, DAY + 12 * H, monkeypatch)
    assert html.count("<div class=\"pbig\">Off</div>") == 2 and "oiban" not in html.split("<style")[0]
    assert 'class="oiban" role="status"' not in html


def test_another_account_sees_its_own_limits_never_the_followed_one_s(tmp_path, monkeypatch):
    """Story 7.4 (SP-REQ-37, SP-REQ-76): every account its own two cards and banner, from its own counters."""
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    _scene(tmp_path, lines=[_read(DAY + 11 * H, "-215.00", "2.15", 1, ct.DAY_LOSS, "-120.00", "-95.00")])
    v = lv.view_of(tmp_path, OTHER, DAY + 12 * H)
    assert v["state"] == ct.ACTIVE and v["limits"] == {} and v["reached"] is None
    assert lv.for_page(tmp_path, OTHER, DAY + 12 * H) == "" and lv.view_of(tmp_path, None, DAY) is None
    assert "No alerts until 00:00 UTC" in lv.for_page(tmp_path, ADDR, DAY + 12 * H)


def test_the_edit_sheet_s_script_runs_under_the_pages_policy():
    """Its inline script is one of ours (`page_scripts`): Risk's served policy lets it run, by its hash."""
    from openinterests.app import policy
    [body] = policy._SCRIPT.findall(lv.JS)
    with af.account(ADDR):
        page = pp.risk_page(**FIG, limits={"view": {"state": "active", "limits": {}, "capital": None, "waiting": {},
                                                    "reached": None, "last": None, "since": None, "history": []}})
    assert policy._sha(body) in policy.scripts(page)


def test_the_asset_page_draws_the_view_s_banner_and_the_home_has_none():
    from pathlib import Path

    from openinterests.app import asset_page
    assert "spotBan(j.spotting)" in asset_page.SCRIPT
    home = Path(__file__).resolve().parents[1] / "src" / "openinterests" / "app"
    assert not any("limits_view" in p.read_text() for p in home.glob("home*.py"))
