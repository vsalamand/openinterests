"""PROFILE › CAPITAL AND RISK (capital profile mandate, lot 1; Vincent's validated design, 2026-10-12): a
display-only page reached from the account menu. The hero is the cap in use (1 % of `capital.json`); the
allocated capital is stored in `profile.json` and shown, never read by the plans or the trader; the
Hyperliquid balances are read, dated, and « Unknown » — never 0 — when a read fails."""
from __future__ import annotations

import json
import threading
import types

import pytest

from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the SDK types the trader signs with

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


def render(tmp_path, *, allocated=None, risk=("pct", "1"), post=None, now_ms=NOW, dexes=frozenset({"xyz"})):
    if allocated is not None:
        profile.write_profile(tmp_path, allocated, at_ms=now_ms - 60_000)
    if risk is not None:
        profile.write_risk(tmp_path, *risk, at_ms=now_ms - 60_000)
        profile.write_max_drawdown(tmp_path, "100", at_ms=now_ms - 60_000)
    acct = profile.account(tmp_path, ADDR, dexes=dexes, now_ms=now_ms, post=post or fake_info())
    return profile_page.capital_page(profile=profile.read_profile(tmp_path), risk=profile.read_risk(tmp_path),
                                     account=acct, strategy_dexes=set(dexes))


def text(html):
    import re
    body = re.sub(r"<(style|script)[^>]*>.*?</\1>", " ", html.split('<div class="page">', 1)[1], flags=re.S)
    body = re.sub(r"<span[^>]* hidden>[^<]*</span>", " ", body)            # what the screen does not show
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", body)).strip().replace("&gt;", ">")


# -- the store ----------------------------------------------------------------------------------

def test_the_allocated_capital_is_stored_apart_from_the_reference_capital(tmp_path):
    record.write_capital(tmp_path, "500", at_ms=NOW)
    doc = profile.write_profile(tmp_path, "400", at_ms=NOW)
    assert doc == {"allocated_usd": "400", "allocated_at": "2026-10-12T14:30:00.000Z"}
    assert json.loads((tmp_path / "profile.json").read_text()) == doc
    assert record.read_capital(tmp_path)["reference_usd"] == "500"          # untouched
    assert sorted(p.name for p in tmp_path.iterdir()) == ["capital.json", "profile.json", "profile.json.lock"]


@pytest.mark.parametrize("bad", ["0", "-5", "abc", "", "NaN", "Infinity"])
def test_only_a_positive_amount_is_stored(tmp_path, bad):
    with pytest.raises(ValueError):
        profile.write_profile(tmp_path, bad, at_ms=NOW)
    assert profile.read_profile(tmp_path) is None


# -- the page's states --------------------------------------------------------------------------

def test_the_hero_is_the_max_risk_in_percent_of_the_allocated_capital(tmp_path):
    t = text(render(tmp_path, allocated="400"))
    assert "Max risk per trade $4 1% of allocated capital Change max risk" in t
    assert "IN USE" not in t and "FUTURE RULE" not in t and "Risk base" not in t


def test_the_hero_is_the_max_risk_as_a_fixed_amount(tmp_path):
    t = text(render(tmp_path, allocated="400", risk=("usd", "5")))
    assert "Max risk per trade $5 Fixed Change max risk" in t


def test_the_max_risk_not_set_or_without_its_base_is_a_dash(tmp_path):
    assert "Max risk per trade — Change max risk" in text(render(tmp_path, allocated="400", risk=None))
    assert "Max risk per trade — 1% of allocated capital" in text(render(tmp_path / "b", risk=("pct", "1")))


def test_allocated_above_the_account(tmp_path):
    t = text(render(tmp_path, allocated="400"))
    assert "Allocated capital ABOVE ACCOUNT $400 > $81.03" in t
    assert "Change allocated capital" in t
    assert "1R" not in t


def test_allocated_within_the_account(tmp_path):
    t = text(render(tmp_path, allocated="50"))
    assert "Allocated capital $50" in t and "ABOVE ACCOUNT" not in t and "NOT IN USE" not in t


def test_allocated_not_set(tmp_path):
    t = text(render(tmp_path))
    assert "Allocated capital — " in t and "NOT IN USE" not in t


def test_the_hyperliquid_block_lists_where_trading_can_happen(tmp_path):
    t = text(render(tmp_path))
    assert "Hyperliquid Standard · 12 Oct 16:30" in t
    assert "Perps · Hyperliquid $81.03 usable $81.03" in t
    assert "Perps · xyz $0.00" in t
    assert "Spot $12.50" in t
    assert "Total perps $81.03" in t
    for label in ("READY", "EMPTY", "NOT TRADING"):                     # amounts only (Vincent, 2026-10-12)
        assert label not in t


def test_a_dex_no_strategy_trades_is_not_read_nor_shown(tmp_path):
    html = render(tmp_path, post=fake_info(dexes={"test2": ("7.5", "7.5")}))
    t = text(html)
    for other in ("flx", "test1", "test2", "test3"):
        assert f"Perps · {other}" not in t
    assert "Perps · xyz" in t and "Total perps $81.03" in t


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
        assert "Spot · trading $12.50" in t
    else:
        assert "Spot $12.50" in t
    assert "isolated" not in t.lower()


# -- unknown is never zero ----------------------------------------------------------------------

@pytest.mark.parametrize("fail", ["userAbstraction", "perpDexs", "clearinghouseState", "spotClearinghouseState"])
def test_a_failed_read_is_unknown_never_zero(tmp_path, fail):
    t = text(render(tmp_path, allocated="400", post=fake_info(fail=fail)))
    assert "Unknown" in t and "$0" not in t and "0.00" not in t
    assert "Total perps Unknown" in t and "ABOVE ACCOUNT" not in t


def test_an_older_read_dates_the_unknown_without_its_figures(tmp_path):
    profile.account(tmp_path, ADDR, dexes={"xyz"}, now_ms=NOW - 10 * 60_000, post=fake_info())   # 16:20, read
    t = text(render(tmp_path, post=fake_info(fail="clearinghouseState")))
    assert "Hyperliquid Unknown · last 12 Oct 16:20" in t
    assert "81.03" not in t and "Perps · xyz Unknown" in t


def test_no_trader_address_is_unknown(tmp_path):
    acct = profile.account(tmp_path, None, now_ms=NOW, post=fake_info())
    t = text(profile_page.capital_page(profile=None, risk=None, account=acct, strategy_dexes=set()))
    assert "Total perps Unknown" in t and "$0" not in t


def test_one_full_read_per_five_minutes_at_most(tmp_path):
    post = fake_info()
    profile.account(tmp_path, ADDR, dexes={"xyz"}, now_ms=NOW, post=post)
    n = len(post.calls)
    assert n == 1 + 1 + 2 + 1                               # mode, the dex list, the main dex and xyz, spot
    profile.account(tmp_path, ADDR, dexes={"xyz"}, now_ms=NOW + 4 * 60_000, post=post)
    assert len(post.calls) == n
    profile.account(tmp_path, ADDR, dexes={"xyz"}, now_ms=NOW + 5 * 60_000, post=post)
    assert len(post.calls) == 2 * n
    #: a failure is not retried every minute either
    bad = fake_info(fail="userAbstraction")
    assert not profile.account(tmp_path, ADDR, dexes={"xyz"}, now_ms=NOW + 10 * 60_000, post=bad)["ok"]
    assert not profile.account(tmp_path, ADDR, dexes={"xyz"}, now_ms=NOW + 11 * 60_000, post=bad)["ok"]
    assert len(bad.calls) == 1


def test_only_the_main_dex_and_the_strategies_dexes_are_read(tmp_path):
    """VPS, 2026-10-13: Testnet lists ~270 perp dexes; reading each one took 73 s and the every-minute render
    (50 s limit) was killed before it could cache the read — no page was rendered at all."""
    post = fake_info()
    profile.account(tmp_path, ADDR, dexes={"xyz"}, now_ms=NOW, post=post)
    read = [b.get("dex", "") for b in post.calls if b["type"] == "clearinghouseState"]
    assert read == ["", "xyz"]


def test_a_strategy_dex_the_network_does_not_list_is_not_read(tmp_path):
    """VPS, 2026-10-13: the strategies' dexes come from Mainnet's markets; « io » is not a Testnet dex, its read
    answered HTTP 500 and the whole block read Unknown."""
    post = fake_info()
    got = profile.account(tmp_path, ADDR, dexes={"xyz", "io"}, now_ms=NOW, post=post)
    assert got["ok"] and set(got["read"]["perps"]) == {"", "xyz"}
    assert "io" not in [b.get("dex") for b in post.calls if b["type"] == "clearinghouseState"]


def test_a_new_strategy_dex_is_read_without_waiting_five_minutes(tmp_path):
    post = fake_info()
    profile.account(tmp_path, ADDR, dexes={"xyz"}, now_ms=NOW, post=post)
    got = profile.account(tmp_path, ADDR, dexes={"xyz", "flx"}, now_ms=NOW + 60_000, post=post)
    assert set(got["read"]["perps"]) == {"", "xyz", "flx"}


def test_no_explanatory_sentence_on_the_page(tmp_path):
    t = text(render(tmp_path, allocated="400"))
    assert "." not in t.replace("$81.03", "").replace("$12.50", "").replace("$0.00", "")


# -- the account menu ---------------------------------------------------------------------------

def test_every_dashboard_page_names_testnet_as_a_label_then_the_desktop_s_account_chip(monkeypatch):
    """Portfolio mandate rev. 3 §1.1: « Testnet » a label; the account named by the desktop's chip only (hidden on a
    phone, where Portfolio's ⋯ opens the same pages)."""
    monkeypatch.setattr(ui, "ACCOUNT", ADDR)
    for page in (ui.shell("Markets", "Markets", "", network="Testnet"),
                 ui.shell("SUI plan", "Markets", "", tabs=False, network="Testnet")):
        assert '<span class="netl">Testnet</span>' in page and "acctm" not in page
        assert page.count("0x2e50") == 2 and 'class="achip"' in page   # the chip and its menu's title


def test_the_account_is_scoped_to_its_render(tmp_path, monkeypatch):
    """The address never leaks from one render into pages rendered later (the pinned references)."""
    from openinterests.research.momentum_breakout import pages, trader
    p = trader.paths(tmp_path)["state"]
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"account": ADDR}))
    assert ui.ACCOUNT is None
    seen = []
    monkeypatch.setattr(ui, "network_label", lambda n: seen.append(ui.ACCOUNT) or "")
    pages.render_live(tmp_path, [], rendered_ms=NOW)
    assert ADDR in seen and ui.ACCOUNT is None


def test_the_page_is_portfolio_s_risk_view_at_its_address(tmp_path):
    html = render(tmp_path)
    #: PORTFOLIO › RISK (Portfolio mandate rev. 3 §1.1): a page of Portfolio's menu, its way back, the tabs kept
    assert '<a class="back sec" href="portfolio/">‹ Back</a><div class="ptitle">Risk</div>' in html
    assert '<nav class="tabs">' in html and "pviews" not in html
    assert ui.file_of(profile_page.HREF) == "portfolio/risk/index.html"


def test_the_live_render_writes_the_page(tmp_path, monkeypatch):
    from openinterests.research.momentum_breakout import pages, trader
    record.write_capital(tmp_path, "500", at_ms=NOW)
    p = trader.paths(tmp_path)["state"]
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"account": ADDR}))
    monkeypatch.setattr(profile, "_post", fake_info())
    monkeypatch.setattr("openinterests.research.momentum_breakout.market.account_state", lambda a: None)
    files = pages.render_live(tmp_path, [], rendered_ms=NOW, strategy_dexes={"xyz"})
    #: PORTFOLIO › RISK, THE V9'S (Portfolio mandate rev. 3 §1.5): three lines, the capital read; the balances left
    #: with Usable (the v9) — the account's value is Portfolio's head
    t = text(files["portfolio/risk/index.html"])
    #: the admin's reference capital (`capital.json`) is retired (M1b): never read as the trading capital
    assert "Trading capital — ›" in t and "Max drawdown — ›" in t and "Perps · Hyperliquid" not in t
    assert "Set my risk" in t and "portfolio/risk/set/index.html" in files
    assert '<span class="netl">Testnet</span>' in files["index.html"]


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
    assert sorted(p.name for p in tmp_path.iterdir()) == ["capital.json", "profile.json", "profile.json.lock"]


def test_the_risk_endpoint_writes_the_max_risk_only(tmp_path):
    from openinterests.research.momentum_breakout import web_decide as W
    profile.write_profile(tmp_path, "400", at_ms=NOW)
    server = W.serve(_desk(tmp_path), 0)
    port = server.server_address[1]
    try:
        assert _call(port, "/api/profile/risk", {"mode": "usd", "value": "5"}, header=False)[0] == 403
        for bad in ({"mode": "usd", "value": "0"}, {"mode": "pct", "value": "101"}, {"mode": "eur", "value": "5"},
                    {"mode": "pct", "value": None}, {"mode": None, "value": "1"}):
            status, got = _call(port, "/api/profile/risk", bad)
            assert status == 400 and not got["ok"]
        assert profile.read_risk(tmp_path) is None
        status, got = _call(port, "/api/profile/risk", {"mode": "pct", "value": "1.5"})
        assert status == 200 and got["risk"] == {"mode": "pct", "value": "1.5"}
    finally:
        server.shutdown()
    #: the allocated capital is kept, and the max risk is read back
    assert profile.read_profile(tmp_path)["allocated_usd"] == "400"
    assert profile.read_risk(tmp_path) == {"mode": "pct", "value": "1.5"}
    profile.write_profile(tmp_path, "500", at_ms=NOW)
    assert profile.read_risk(tmp_path) == {"mode": "pct", "value": "1.5"}
    assert sorted(p.name for p in tmp_path.iterdir()) == ["profile.json", "profile.json.lock"]


# -- THE ORDER'S RISK (Vincent, 2026-10-12): min(strategy share of the allocated capital, profile max) ---------

def _set(root, allocated="400", risk=("pct", "1")):
    if allocated is not None:
        profile.write_profile(root, allocated, at_ms=NOW)
    if risk is not None:
        profile.write_risk(root, *risk, at_ms=NOW)
        profile.write_max_drawdown(root, "100", at_ms=NOW)


@pytest.mark.parametrize("allocated, risk, fraction, usd, source, basis", [
    ("400", ("usd", "5"), "0.01", "4.00", "strategy", "1% of $400"),         # strategy 1 % = $4 < max $5
    ("400", ("usd", "3"), "0.01", "3.00", "max", "max $3"),                   # max $3 < strategy $4
    ("400", ("pct", "1"), "0.02", "4.00", "max", "max 1% of $400"),         # strategy 2 % = $8 > max 1 % = $4
    ("400", ("pct", "3"), "0.02", "8.00", "strategy", "2% of $400"),         # strategy 2 % = $8 < max 3 % = $12
    ("81.03", ("usd", "5"), "0.01", "0.81", "strategy", "1% of $81.03"),
])
def test_the_risk_is_the_smaller_of_the_strategy_and_the_max(tmp_path, allocated, risk, fraction, usd, source, basis):
    _set(tmp_path, allocated, risk)
    b, why = profile.budget(tmp_path, fraction)
    assert why == "" and (b["usd"], b["source"], b["basis"]) == (usd, source, basis)


@pytest.mark.parametrize("allocated, risk, why", [(None, ("usd", "5"), "Allocated capital not set"),
                                                  ("400", None, "Max risk not set"),
                                                  (None, None, "Allocated capital not set")])
def test_no_allocated_capital_or_no_max_is_no_figure_never_a_default(tmp_path, allocated, risk, why):
    _set(tmp_path, allocated, risk)
    assert profile.budget(tmp_path, None) == (None, why)
    plan = profile.attach(tmp_path, {"initial_stop": "90", "reference_capital_usd": "500"})
    assert plan["risk_unset"] == why and "risk_budget" not in plan
    from openinterests.research.momentum_breakout import testnet as tn
    assert tn.size_at(plan, "100", 2) == (None, why)


def test_a_plan_without_its_strategy_s_fraction_has_no_size_never_a_default(tmp_path):
    """Mainnet readiness plan, M1b: no default 1 %. A recommendation carries its strategy's fraction, a Momentum plan
    fiche Momentum's own rule; a plan with neither has no figure."""
    from openinterests.research.momentum_breakout import testnet as tn
    _set(tmp_path, "400", ("usd", "50"))
    assert profile.budget(tmp_path, None) == (None, profile.NO_FRACTION)
    plan = profile.attach(tmp_path, {"initial_stop": "90", "reference_capital_usd": "500"})
    assert plan["risk_unset"] == profile.NO_FRACTION and tn.size_at(plan, "100", 2) == (None, profile.NO_FRACTION)
    #: a strategy above 1 % is taken as it is, capped by the Profile's max only (no « the trader applies 1 % »)
    b, _ = profile.budget(tmp_path, "0.03")
    assert (b["usd"], b["source"]) == ("12.00", "strategy")


def test_an_unreadable_profile_is_no_figure(tmp_path):
    (tmp_path / "profile.json").write_text("{not json")
    assert profile.budget(tmp_path, None) == (None, "Allocated capital not set")


def _plan(root, *, short=False, stop="95", capital="500", fraction="0.01"):
    p = {"initial_stop": stop, "reference_capital_usd": capital, **({"risk_fraction": fraction} if fraction else {}),
         **({"direction": "short"} if short else {})}
    return profile.attach(root, p)


@pytest.mark.parametrize("short, limit, stop, size", [(False, "100", "95", "0.8"),   # $4 / 5 = 0.8
                                                      (True, "100", "105", "0.8")])
def test_the_size_takes_the_risk_both_sides(tmp_path, short, limit, stop, size):
    from decimal import Decimal as D
    from openinterests.research.momentum_breakout import testnet as tn
    _set(tmp_path, "400", ("usd", "5"))
    got, why = tn.size_at(_plan(tmp_path, short=short, stop=stop), limit, 2)
    assert why == "" and got == D(size)


def test_the_value_cap_is_the_allocated_capital_not_the_reference(tmp_path):
    """Vincent, 2026-10-13: the position's value is capped at the allocated capital (tests/test_allocated_value_cap.py)."""
    from decimal import Decimal as D
    from openinterests.research.momentum_breakout import testnet as tn
    _set(tmp_path, "300", ("usd", "100"))
    #: risk $3 (1 % of $300) over a 1 % stop would be 3 units: at $300 / 100 the cap gives 3 too — the reference
    #: $500 or $50 changes nothing
    assert tn.size_at(_plan(tmp_path, stop="99"), "100", 2) == (D("3"), "")
    assert tn.size_at(_plan(tmp_path, stop="99", capital="50"), "100", 2) == (D("3"), "")


def test_under_hyperliquid_s_10_dollar_minimum_no_order(tmp_path):
    from openinterests.research.momentum_breakout import testnet as tn
    _set(tmp_path, "81.03", ("usd", "5"))
    size, why = tn.size_at(_plan(tmp_path, stop="90"), "100", 3)        # $0.81 / 10 = 0.081 → $8.10
    assert size is None and "$0.81 risk is worth under Hyperliquid's" in why


def test_the_quote_records_the_risk_and_its_source(tmp_path):
    from openinterests.research.momentum_breakout import quotes
    _set(tmp_path, "400", ("usd", "3"))
    plan = dict(_plan(tmp_path), entry_window={"max_price": "101"})
    q, why = quotes.quote(plan, book="100", sz_decimals=2, limit_px="101", free="1000", max_leverage=10)
    assert why == "" and q["risk_budget_usd"] == "3.00" and q["risk_source"] == "max" and q["risk_basis"] == "max $3"
    #: the max changes before Confirm: the quote is no longer sendable as it is
    profile.write_risk(tmp_path, "usd", "2", at_ms=NOW)
    profile.write_max_drawdown(tmp_path, "100", at_ms=NOW)
    assert quotes.sendable(q, _plan(tmp_path), book="100", sz_decimals=2, free="1000", max_leverage=10).startswith(
        "the size at the limit is now")
    profile.write_risk(tmp_path, "usd", "3", at_ms=NOW)
    profile.write_max_drawdown(tmp_path, "100", at_ms=NOW)
    assert quotes.sendable(q, _plan(tmp_path), book="100", sz_decimals=2, free="1000", max_leverage=10) == ""


def test_no_order_path_reads_capital_json_for_the_risk_any_more():
    """The size rule takes its risk and its value cap from the profile, never from `capital.json`."""
    from pathlib import Path
    src = (Path(profile.__file__).parent / "testnet.py").read_text()
    body = src[src.index("def size_at"):src.index("def size_for")]
    assert 'plan.get("risk_budget")' in body and "RISK_FRACTION" not in body and "reference_capital" not in body


# -- the order path, end to end on the Testnet double (shown = sent, both sides) ----------------------------------

def _quotes(tn, event):
    from openinterests.research.momentum_breakout import quotes
    return [l for l in map(json.loads, (tn.sc.approval / quotes.FILE).read_text().splitlines()) if l["event"] == event]


def test_a_long_is_sized_on_the_profile_max_and_sends_exactly_the_quote_shown(tmp_path, sdk_types):
    """$10,000 allocated, max $50: the strategy's 1 % ($100) is above the max — $50 between the IOC limit 3.4569
    and the stop 3.18 → 50 / 0.2769 = 180.57 → 180 (without the max: 361)."""
    from decimal import Decimal as D
    from tests.momentum_v3_example import PID
    from tests.test_momentum_testnet_trader import TN
    tn = TN(tmp_path)
    _set(tn.sc.root, "10000", ("usd", "50"))
    tn.notify()
    tn.sc.press("a", PID)
    screen = tn.sc.double.envoyes[tn.sc.card(PID)]["text"]
    assert "Entry <b>≤ 3.4569</b>\nSize <b>180 COINA</b>" in screen
    [shown] = _quotes(tn, "shown")
    assert (shown["qty"], shown["risk_budget_usd"], shown["risk_source"], shown["risk_basis"]) == \
        ("180", "50.00", "max", "max $50")
    assert tn.sc.press("c", PID)["verdict"] == "approuvée"
    tn.cycle(dt=2)
    [order] = tn.orders(buy=True)
    assert (D(str(order["sz"])), D(str(order["px"]))) == (D(shown["qty"]), D(shown["limit_px"]))


def test_the_profile_changed_between_approve_and_confirm_shows_a_new_quote(tmp_path, sdk_types):
    """Max $50 at Approve (180), $40 before Confirm: Confirm shows the new order — 40 / 0.2769 = 144.45 → 144 —
    and asks again; nothing is sent until it is confirmed, then exactly 144."""
    from decimal import Decimal as D
    from tests.momentum_v3_example import PID
    from tests.test_momentum_testnet_trader import TN
    tn = TN(tmp_path)
    _set(tn.sc.root, "10000", ("usd", "50"))
    tn.notify()
    tn.sc.press("a", PID)
    profile.write_risk(tn.sc.root, "usd", "40", at_ms=NOW)
    profile.write_max_drawdown(tn.sc.root, "100", at_ms=NOW)
    assert tn.sc.press("c", PID)["verdict"] != "approuvée"
    screen = tn.sc.double.envoyes[tn.sc.card(PID)]["text"]
    assert "Size <b>144 COINA</b>" in screen
    tn.cycle(dt=2)
    assert tn.orders(buy=True) == []
    assert tn.sc.press("c", PID)["verdict"] == "approuvée"
    tn.cycle(dt=2)
    [order] = tn.orders(buy=True)
    assert D(str(order["sz"])) == 144 and _quotes(tn, "confirmed")[-1]["qty"] == "144"


def test_without_an_allocated_capital_approve_shows_why_and_nothing_is_sent(tmp_path, sdk_types):
    from tests.momentum_v3_example import PID
    from tests.test_momentum_testnet_trader import TN
    tn = TN(tmp_path)
    (tn.sc.root / "profile.json").unlink()
    tn.notify()
    tn.sc.press("a", PID)
    tn.sc.press("c", PID)
    tn.cycle(dt=2)
    assert tn.orders(buy=True) == []
    texts = " ".join(m.get("text", "") for m in tn.sc.double.envoyes.values() if isinstance(m, dict))
    assert "Allocated capital not set" in texts


def test_a_short_is_sized_on_the_profile_max_and_sends_exactly_the_quote_shown(tmp_path, sdk_types):
    """The short: 0.2 % under the bid 3.45 → 3.4431; max $50 under the strategy's 1 % of $10,000 ($100):
    50 / (3.70 − 3.4431) = 194.63 → 194 (without the max: 389)."""
    from decimal import Decimal as D
    from tests.test_recommendations_trader import ShortTN
    from tests.profile_scene import set_profile
    s = ShortTN(tmp_path)
    set_profile(s.tn.sc.root, "10000", ("usd", "50"))       # dated before the scene's send, as any Profile set
    s.confirm()
    s.tn.cycle(dt=2)
    [entry] = s.tn.orders(buy=False)
    [shown] = _quotes(s.tn, "shown")
    assert shown["risk_source"] == "max" and shown["qty"] == "194"
    assert (D(str(entry["sz"])), D(str(entry["px"]))) == (D("194"), D(shown["limit_px"]))


def test_the_strategy_s_share_decides_when_under_the_max(tmp_path, sdk_types):
    """$400 allocated, max $5: the strategy's 1 % is $4 — $4 / 0.2769 = 14.44 → 14 COINA ($48)."""
    from decimal import Decimal as D
    from tests.momentum_v3_example import PID
    from tests.test_momentum_testnet_trader import TN
    tn = TN(tmp_path)
    _set(tn.sc.root, "400", ("usd", "5"))
    tn.notify()
    tn.sc.press("a", PID)
    [shown] = _quotes(tn, "shown")
    assert (shown["qty"], shown["risk_source"], shown["risk_basis"]) == ("14", "strategy", "1% of $400")
    tn.sc.press("c", PID)
    tn.cycle(dt=2)
    [order] = tn.orders(buy=True)
    assert D(str(order["sz"])) == 14


def test_without_a_profile_a_card_and_a_block_say_what_is_missing_never_a_zero(tmp_path):
    """UNKNOWN is never FLAT: no allocated capital, no size — the card and the trade block say why, no « 0 »."""
    from openinterests.research.momentum_breakout import market, telegram as tg
    from tests.momentum_v3_example import v3_fiche
    f = profile.attach(tmp_path, v3_fiche())
    card = tg.plan_card(f, 1, price=("3.45", NOW))
    assert "Size <b>—</b> · Allocated capital not set" in card and "≈ 0" not in card and "$0" not in card
    n = tg.numbers(f, price=("3.45", NOW))
    block = market.plan_block(f, n=n, grey=False)
    assert "<span>Size</span><b>— · Allocated capital not set</b>" in block
    #: NO RISK LINE IN THE BLOCK (Vincent, 2026-10-13: it repeated the SL)
    assert "<span>Risk</span>" not in block


def test_the_trade_block_has_no_risk_line_before_or_at_confirm(tmp_path):
    from openinterests.research.momentum_breakout import market, telegram as tg
    from tests.momentum_v3_example import v3_fiche
    _set(tmp_path, "400", ("usd", "3"))
    f = profile.attach(tmp_path, v3_fiche())
    block = market.plan_block(f, n=tg.numbers(f, price=("3.45", NOW)), grey=False)
    rows = market.quote_rows(f, {"limit_px": "3.4569", "qty": "10", "side": "long", "risk_budget_usd": "3.00",
                                 "risk_basis": "max $3", "risk_allocated_usd": "400"})
    for html in (block, rows):
        assert "<span>Risk</span>" not in html and "<span>SL</span>" in html
    assert "$0" not in block


def test_a_round_size_reads_as_a_number_never_in_exponent_form():
    """Found on the lot-2 screens: a quote of 10 COINA read « 1E+1 COINA » (`Decimal.normalize`)."""
    from openinterests.research.momentum_breakout import market
    f = {"instrument": "COINA", "initial_stop": "3.18", "target": {"price": "3.62"}, "reference_capital_usd": "500"}
    rows = market.quote_rows(f, {"limit_px": "3.4569", "qty": "10", "side": "long"})
    assert "10 COINA" in rows and "E+" not in rows


# -- the leftovers, aligned on the allocated capital (Vincent, 2026-10-13) ---------------------------------------

def test_the_risk_taken_at_the_fill_is_a_share_of_the_allocated_capital(tmp_path, sdk_types):
    """$400 allocated, max $5: 14 COINA filled at 3.45, stop 3.18 → $3.78 at risk, 0.94 % of $400 (not of $10,000)."""
    from decimal import Decimal as D
    from openinterests.research.momentum_breakout import record as rec
    from tests.momentum_v3_example import PID
    from tests.test_momentum_testnet_trader import TN
    tn = TN(tmp_path)
    _set(tn.sc.root, "400", ("usd", "5"))
    tn.notify()
    tn.confirm()
    tn.cycle(dt=2)
    tn.cycle(dt=11)
    ex = rec.Store(tn.sc.root).load(PID)["execution"]
    risk = D(ex["risk_taken_usd"])
    assert ex["risk_taken_pct"] == str((risk / D("400") * 100).quantize(D("0.01")))
    [sent] = tn.log("sent")
    assert sent["allocated_usd"] == "400"


def test_a_v2_plan_states_its_risk_on_the_allocated_capital(tmp_path):
    from openinterests.research.momentum_breakout import pages, telegram as tg
    from tests.momentum_v3_example import EXAMPLE
    _set(tmp_path, "400", ("usd", "5"))
    f = profile.attach(tmp_path, dict(EXAMPLE))
    pct = profile.share_text(f, f["risk_ref_usd"])
    assert pct.endswith("% of allocated capital") and "reference" not in pct
    assert "% of reference capital" not in pages.risk_line(f) and pct in pages.risk_line(f)
    page = pages.render_plan(dict(EXAMPLE), rendered_ms=NOW, root=tmp_path)
    assert "% of reference capital" not in page and "% of allocated capital" in page
    card = tg.card(f, 3)
    assert "% of capital" not in card and pct in card
    #: no profile: what is missing, never a share of another capital
    bare = profile.attach(tmp_path / "none", dict(EXAMPLE))
    assert profile.share_text(bare, "5") == "Allocated capital not set"
