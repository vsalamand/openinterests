"""PROFILE › CAPITAL AND RISK (capital profile mandate, lot 1; Vincent's validated design, 2026-10-12): a
display-only page reached from the account menu. The hero is the cap in use (1 % of `capital.json`); the
allocated capital is stored in `profile.json` and shown, never read by the plans or the trader; the
Hyperliquid balances are read, dated, and « Unknown » — never 0 — when a read fails."""
from __future__ import annotations

import json
import threading
import types

import pytest

from openinterests.research.momentum_breakout import profile, profile_page, record, ui

ADDR = "0x2e5000000000000000000000000000000000006ba7"
#: 16:30 Paris on 2026-10-12 (14:30 UTC)
NOW = 1791815400000
CAPITAL = {"reference_usd": "500", "set_at": "2026-09-29T18:51:36.000Z"}
TESTNET_DEXES = ["xyz", "flx", "test1", "test2", "test3"]


def fake_info(*, mode="disabled", main=("81.03", "81.03"), dexes=None, spot="12.5", fail=None):
    """Hyperliquid's info endpoint as the Testnet account answers it; `fail` names a request type that errors."""
    dexes = dexes if dexes is not None else {}
    calls = []

    def post(body):
        calls.append(body)
        if body["type"] == fail:
            raise OSError("unreachable")
        if body["type"] == "userAbstraction":
            return mode
        if body["type"] == "perpDexs":
            return [None, *({"name": n} for n in TESTNET_DEXES)]
        if body["type"] == "clearinghouseState":
            v, w = main if "dex" not in body else dexes.get(body["dex"], ("0.0", "0.0"))
            return {"marginSummary": {"accountValue": v}, "withdrawable": w}
        if body["type"] == "spotClearinghouseState":
            return {"balances": [{"coin": "USDC", "total": spot, "hold": "0"},
                                 {"coin": "HYPE", "total": "3", "hold": "0"}]}
        raise AssertionError(body)
    post.calls = calls
    return post


def render(tmp_path, *, allocated=None, post=None, now_ms=NOW, dexes=frozenset({"xyz"}), capital=CAPITAL):
    if allocated is not None:
        profile.write_profile(tmp_path, allocated, at_ms=now_ms - 60_000)
    acct = profile.account(tmp_path, ADDR, now_ms=now_ms, post=post or fake_info())
    return profile_page.capital_page(capital=capital, profile=profile.read_profile(tmp_path), account=acct,
                                     strategy_dexes=set(dexes))


def text(html):
    import re
    body = re.sub(r"<(style|script)[^>]*>.*?</\1>", " ", html.split('<div class="page">', 1)[1], flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", body)).strip().replace("&gt;", ">")


# -- the store ----------------------------------------------------------------------------------

def test_the_allocated_capital_is_stored_apart_from_the_reference_capital(tmp_path):
    record.write_capital(tmp_path, "500", at_ms=NOW)
    doc = profile.write_profile(tmp_path, "400", at_ms=NOW)
    assert doc == {"allocated_usd": "400", "set_at": "2026-10-12T14:30:00.000Z"}
    assert json.loads((tmp_path / "profile.json").read_text()) == doc
    assert record.read_capital(tmp_path)["reference_usd"] == "500"          # untouched
    assert sorted(p.name for p in tmp_path.iterdir()) == ["capital.json", "profile.json"]


@pytest.mark.parametrize("bad", ["0", "-5", "abc", "", "NaN", "Infinity"])
def test_only_a_positive_amount_is_stored(tmp_path, bad):
    with pytest.raises(ValueError):
        profile.write_profile(tmp_path, bad, at_ms=NOW)
    assert profile.read_profile(tmp_path) is None


# -- the page's states --------------------------------------------------------------------------

def test_the_hero_is_the_global_cap_in_use(tmp_path):
    t = text(render(tmp_path))
    assert "Max risk per trade $5 IN USE 1 % · reference $500 · 29 Sep" in t


def test_allocated_above_the_account(tmp_path):
    t = text(render(tmp_path, allocated="400"))
    assert "Allocated capital ABOVE ACCOUNT $400 > $81.03" in t
    assert "Risk base FUTURE RULE $81.03" in t
    assert "Change allocated capital" in t
    assert "1R" not in t


def test_allocated_within_the_account(tmp_path):
    t = text(render(tmp_path, allocated="50"))
    assert "Allocated capital NOT IN USE $50" in t and "ABOVE ACCOUNT" not in t
    assert "Risk base FUTURE RULE $50" in t


def test_allocated_not_set(tmp_path):
    t = text(render(tmp_path))
    assert "Allocated capital — " in t and "NOT IN USE" not in t
    assert "Risk base FUTURE RULE —" in t


def test_the_hyperliquid_block_lists_where_trading_can_happen(tmp_path):
    t = text(render(tmp_path))
    assert "Hyperliquid Standard · 12 Oct 16:30" in t
    assert "Perps · Hyperliquid READY $81.03 usable $81.03" in t
    assert "Perps · xyz EMPTY $0.00" in t
    assert "Spot NOT TRADING $12.50" in t
    assert "Total perps $81.03" in t


def test_the_empty_test_dexes_are_never_shown_but_a_balance_is(tmp_path):
    html = render(tmp_path, post=fake_info(dexes={"test2": ("7.5", "7.5")}))
    t = text(html)
    for empty in ("flx", "test1", "test3"):
        assert f"Perps · {empty}" not in t
    assert "Perps · test2 READY $7.50" in t and "Perps · xyz" in t
    assert "Total perps $88.53" in t


def test_without_a_strategy_dex_only_the_main_dex_and_balances(tmp_path):
    t = text(render(tmp_path, dexes=set()))
    assert "Perps · xyz" not in t and "Perps · Hyperliquid" in t


@pytest.mark.parametrize("mode, label", [("disabled", "Standard"), ("default", "Standard"),
                                         ("unifiedAccount", "Unified"), ("portfolioMargin", "Portfolio margin"),
                                         ("dexAbstraction", "Dex abstraction")])
def test_the_account_mode_labels(tmp_path, mode, label):
    t = text(render(tmp_path, post=fake_info(mode=mode)))
    assert f"Hyperliquid {label} · 12 Oct 16:30" in t
    if mode in ("unifiedAccount", "portfolioMargin"):
        assert "Spot · trading READY $12.50" in t and "NOT TRADING" not in t
    else:
        assert "Spot NOT TRADING $12.50" in t
    assert "isolated" not in t.lower()


# -- unknown is never zero ----------------------------------------------------------------------

@pytest.mark.parametrize("fail", ["userAbstraction", "perpDexs", "clearinghouseState", "spotClearinghouseState"])
def test_a_failed_read_is_unknown_never_zero(tmp_path, fail):
    t = text(render(tmp_path, allocated="400", post=fake_info(fail=fail)))
    assert "Unknown" in t and "$0" not in t and "0.00" not in t
    assert "Risk base FUTURE RULE Unknown" in t and "Total perps Unknown" in t
    assert "ABOVE ACCOUNT" not in t and "READY" not in t and "EMPTY" not in t


def test_an_older_read_dates_the_unknown_without_its_figures(tmp_path):
    profile.account(tmp_path, ADDR, now_ms=NOW - 10 * 60_000, post=fake_info())        # 16:20, read
    t = text(render(tmp_path, post=fake_info(fail="clearinghouseState")))
    assert "Hyperliquid Unknown · last 12 Oct 16:20" in t
    assert "81.03" not in t and "Perps · xyz Unknown" in t


def test_no_trader_address_is_unknown(tmp_path):
    acct = profile.account(tmp_path, None, now_ms=NOW, post=fake_info())
    t = text(profile_page.capital_page(capital=CAPITAL, profile=None, account=acct, strategy_dexes=set()))
    assert "Total perps Unknown" in t and "$0" not in t


def test_one_full_read_per_five_minutes_at_most(tmp_path):
    post = fake_info()
    profile.account(tmp_path, ADDR, now_ms=NOW, post=post)
    n = len(post.calls)
    assert n == 2 + 1 + len(TESTNET_DEXES) + 1
    profile.account(tmp_path, ADDR, now_ms=NOW + 4 * 60_000, post=post)
    assert len(post.calls) == n
    profile.account(tmp_path, ADDR, now_ms=NOW + 5 * 60_000, post=post)
    assert len(post.calls) == 2 * n
    #: a failure is not retried every minute either
    bad = fake_info(fail="perpDexs")
    assert not profile.account(tmp_path, ADDR, now_ms=NOW + 10 * 60_000, post=bad)["ok"]
    assert not profile.account(tmp_path, ADDR, now_ms=NOW + 11 * 60_000, post=bad)["ok"]
    assert len(bad.calls) == 2


def test_no_explanatory_sentence_on_the_page(tmp_path):
    t = text(render(tmp_path, allocated="400"))
    assert "." not in t.replace("$81.03", "").replace("$12.50", "").replace("$0.00", "")


# -- the account menu ---------------------------------------------------------------------------

def test_every_dashboard_page_has_the_account_menu(monkeypatch):
    monkeypatch.setattr(ui, "ACCOUNT", ADDR)
    for page in (ui.shell("Markets", "Markets", ""), ui.shell("SUI plan", "Markets", "", tabs=False)):
        assert '<details class="acctm">' in page
        assert "Testnet · 0x2e50…6ba7" in page
        assert '<a href="profile/capital/">Capital and risk</a>' in page
    monkeypatch.setattr(ui, "ACCOUNT", None)
    assert "Testnet ·" not in ui.shell("Markets", "Markets", "")


def test_the_menu_s_account_is_scoped_to_its_render(tmp_path):
    """The address never leaks from one render into pages rendered later (the pinned references)."""
    from openinterests.research.momentum_breakout import pages, trader
    p = trader.paths(tmp_path)["state"]
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"account": ADDR}))
    assert ui.ACCOUNT is None
    assert "0x2e50…6ba7" in pages.render_live(tmp_path, [], rendered_ms=NOW)["index.html"]
    assert ui.ACCOUNT is None and "0x2e50" not in ui.shell("Markets", "Markets", "")


def test_the_page_is_a_detail_page_at_its_address(tmp_path):
    html = render(tmp_path)
    assert 'class="backbtn"' in html and '<nav class="tabs">' not in html
    assert ui.file_of(profile_page.HREF) == "profile/capital/index.html"


def test_the_live_render_writes_the_page(tmp_path, monkeypatch):
    from openinterests.research.momentum_breakout import pages, trader
    record.write_capital(tmp_path, "500", at_ms=NOW)
    p = trader.paths(tmp_path)["state"]
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"account": ADDR}))
    monkeypatch.setattr(profile, "_post", fake_info())
    monkeypatch.setattr("openinterests.research.momentum_breakout.market.account_state", lambda a: None)
    files = pages.render_live(tmp_path, [], rendered_ms=NOW, strategy_dexes={"xyz"})
    t = text(files["profile/capital/index.html"])
    assert "$5" in t and "Perps · Hyperliquid READY" in t and "Perps · xyz EMPTY" in t
    assert "Testnet · 0x2e50…6ba7" in files["index.html"]


def test_the_admin_form_s_date_without_milliseconds_reads():
    page = profile_page.capital_page(capital={"reference_usd": "500", "set_at": "2026-09-01T08:00:00Z"},
                                     profile=None, account={"ok": False, "read": None}, strategy_dexes=set())
    assert "reference $500 · 1 Sep" in text(page)


def test_the_dexes_the_active_strategies_can_trade():
    """Read on the capture by the strategies' own universe (outside every order path: the pilot's render)."""
    from openinterests.research.strategies import engine
    docs = [{"selection": {"universe": {"markets": "all", "notional_24h_floor": "5000000"}}},
            {"selection": {"universe": {"markets": "first", "notional_24h_floor": "0"}}}]
    cap = {"ctx": {"BTC": [0, 1, 0, 0, 9e9], "xyz:AMD": [0, 1, 0, 0, 6e6], "flx:OIL": [0, 1, 0, 0, 1e6]}}
    import unittest.mock as m
    with m.patch.object(engine, "active_documents", lambda root: docs):
        assert engine.tradable_dexes("root", cap) == {"xyz"}
    assert engine.tradable_dexes("root", None) == set()


# -- the endpoint -------------------------------------------------------------------------------

def _desk(root):
    from openinterests.research.momentum_breakout import web_decide as W
    service = types.SimpleNamespace(_momentum=root, _now=lambda: "2026-10-12T14:30:00Z", _verrou=threading.Lock())
    return W.Desk(service, W.Sessions(root / "s.json"))


def _call(port, path, body, *, header=True):
    import http.client
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    headers = {"Content-Type": "application/json", **({"X-OI-Decide": "1"} if header else {})}
    c.request("POST", path, body=json.dumps(body), headers=headers)
    r = c.getresponse()
    return r.status, json.loads(r.read())


def test_the_endpoint_writes_profile_json_only(tmp_path):
    from openinterests.research.momentum_breakout import web_decide as W
    record.write_capital(tmp_path, "500", at_ms=NOW)
    before = (tmp_path / "capital.json").read_bytes()
    server = W.serve(_desk(tmp_path), 0)
    port = server.server_address[1]
    try:
        assert _call(port, "/api/profile/allocated", {"amount": "400"}, header=False)[0] == 403
        assert profile.read_profile(tmp_path) is None
        for bad in ("0", "-1", "x", None):
            status, got = _call(port, "/api/profile/allocated", {"amount": bad})
            assert status == 400 and not got["ok"]
        assert profile.read_profile(tmp_path) is None
        status, got = _call(port, "/api/profile/allocated", {"amount": "400"})
        assert status == 200 and got["ok"] and got["allocated_usd"] == "400"
    finally:
        server.shutdown()
    assert profile.read_profile(tmp_path)["allocated_usd"] == "400"
    assert (tmp_path / "capital.json").read_bytes() == before
    assert sorted(p.name for p in tmp_path.iterdir()) == ["capital.json", "profile.json"]


def test_sizing_still_reads_capital_json_and_never_profile_json():
    """Nothing here acts on orders: the plans and the trader keep `capital.json` (lot 2 waits for a GO)."""
    from pathlib import Path
    src = Path(profile.__file__).parent
    for name in ("plans.py", "testnet.py", "trader.py", "record.py"):
        code = (src / name).read_text()
        assert "profile.json" not in code and "read_profile" not in code and "allocated_usd" not in code
    for name in ("detect.py", "trader.py"):                  # the plans are priced and the orders sized on it
        assert "read_capital(root)" in (src / name).read_text()
