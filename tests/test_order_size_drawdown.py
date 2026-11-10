"""THE ORDER'S SIZE ON THE TOLERATED DRAWDOWN (Portfolio mandate rev. 3 §1.6; capital contract R6 §1.3, §2.2), on the
v9 scene — trading capital $10,000, max drawdown 20 %, max loss 1 %: the targeted daily move is capital × 20 % ÷ 2.5 ÷
√365 = $41.87; each position the smallest of three sizes — the max loss at the stop, the capital, the targeted daily
move over the asset's daily move in dollars —; a risk forced for one trade sized by the stop and the capital alone, at
most the max loss; no daily volatility readable, or no drawdown set: no figure, no order."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.research import manual, recommendations as recs
from openinterests.research.momentum_breakout import asset_page, chart, profile, testnet as tn

T = 1_794_300_000_000


@pytest.fixture
def root(tmp_path):
    profile.write_profile(tmp_path, "10000", at_ms=T)
    profile.write_max_drawdown(tmp_path, "20", at_ms=T)
    profile.write_risk(tmp_path, "pct", "1", at_ms=T)
    return tmp_path


def plan(root, monkeypatch, *, coin="BTC", entry="100000", stop="97000", target="106000", vol="0.025", forced=None):
    monkeypatch.setattr(profile, "_volatility", lambda r, c, now_ms: None if vol is None else D(vol))
    m = manual.build(coin=coin, direction="long", entry={"kind": "limit", "price": entry}, stop=stop, target=target,
                     now_ms=T)
    if forced is not None:
        m["forced_risk_usd"] = forced
    return profile.attach(root, recs.as_plan(m), now_ms=T)


def test_the_targeted_daily_move_is_capital_times_drawdown_over_2_5_over_root_365(root):
    assert profile.daily_target(D("10000"), D("20")).quantize(D("0.01")) == D("41.87")
    b, why = profile.manual_budget(root)
    assert why == "" and b["max_usd"] == "100.00" and D(b["daily_target_usd"]).quantize(D("0.01")) == D("41.87")


def test_btc_at_2_5_percent_a_day_is_sized_by_the_daily_move(root, monkeypatch):
    p = plan(root, monkeypatch)
    #: max loss 100 / 3 000 = 0.03333 · capital 10 000 / 100 000 = 0.1 · 41.87 / (100 000 × 2.5 %) = 0.016746…
    assert tn.size_at(p, D("100000"), 5) == (D("0.01674"), "")
    assert p["vol_1d"] == "0.025"


def test_meme_at_9_percent_a_day(root, monkeypatch):
    p = plan(root, monkeypatch, coin="MEME", entry="1", stop="0.95", target="1.15", vol="0.09")
    assert tn.size_at(p, D("1"), 0) == (D("465"), "")                   # 41.87 / (1 × 9 %) = 465.18…


def test_the_max_loss_bounds_when_the_stop_is_wide(root, monkeypatch):
    p = plan(root, monkeypatch, entry="100000", stop="80000", vol="0.001")
    assert tn.size_at(p, D("100000"), 5) == (D("0.005"), "")            # 100 / 20 000; the daily move 0.41867


def test_the_capital_bounds_a_quiet_asset_with_a_near_stop(root, monkeypatch):
    p = plan(root, monkeypatch, entry="100000", stop="99990", vol="0.0001")
    assert tn.size_at(p, D("100000"), 5) == (D("0.1"), "")              # 10 000 / 100 000


def test_a_risk_forced_for_this_trade_sizes_by_the_stop_and_the_capital_alone(root, monkeypatch):
    p = plan(root, monkeypatch, forced="80")
    assert p["risk_budget"]["forced"] is True and p["risk_budget"]["usd"] == "80.00"
    assert tn.size_at(p, D("100000"), 5) == (D("0.02666"), "")          # 80 / 3 000, above the daily move's 0.01674
    assert profile.read_risk(root) == {"mode": "pct", "value": "1"}      # the Profile unchanged


@pytest.mark.parametrize("forced", ["100.01", "0", "-5"])
def test_a_forced_risk_above_the_max_loss_or_not_positive_gives_no_figure(root, monkeypatch, forced):
    p = plan(root, monkeypatch, forced=forced)
    assert "risk_budget" not in p and p["risk_unset"] == "Max $100"
    assert tn.size_at(p, D("100000"), 5) == (None, "Max $100")


def test_a_forced_risk_at_the_max_loss_is_accepted(root, monkeypatch):
    p = plan(root, monkeypatch, forced="100")
    assert tn.size_at(p, D("100000"), 5) == (D("0.03333"), "")


def test_no_daily_volatility_no_size_and_no_order(root, monkeypatch):
    for vol in (None, "0"):
        p = plan(root, monkeypatch, vol=vol)
        assert tn.size_at(p, D("100000"), 5) == (None, tn.VOLATILITY_UNAVAILABLE)
    #: a forced risk too: the volatility is read whatever the risk (R6 §2.2)
    assert tn.size_at(plan(root, monkeypatch, vol=None, forced="80"), D("100000"), 5)[0] is None


def test_no_drawdown_set_no_figure(tmp_path, monkeypatch):
    profile.write_profile(tmp_path, "10000", at_ms=T)
    profile.write_risk(tmp_path, "pct", "1", at_ms=T)
    p = plan(tmp_path, monkeypatch)
    assert p["risk_unset"] == profile.NO_DRAWDOWN and tn.size_at(p, D("100000"), 5)[0] is None


def test_a_strategy_s_trade_is_sized_by_the_daily_move_too(root, monkeypatch):
    monkeypatch.setattr(profile, "_volatility", lambda r, c, now_ms: D("0.025"))
    rec_plan = {"instrument": "BTC", "direction": "long", "initial_stop": "97000", "risk_fraction": "0.01",
                "entry_window": {"max_price": "100000"}}
    p = profile.attach(root, rec_plan, now_ms=T)
    assert p["risk_budget"]["usd"] == "100.00" and tn.size_at(p, D("100000"), 5) == (D("0.01674"), "")


@pytest.mark.parametrize("why, said", [
    (profile.NOT_ALLOCATED, ("Set my risk", "/portfolio/risk/set/")),
    (profile.NO_DRAWDOWN, ("Set my risk", "/portfolio/risk/set/")),
    (tn.VOLATILITY_UNAVAILABLE, ("Volatility unavailable", None)),
    ("the free margin $671 does not cover the $1674.00 position even at 1× isolated, 2% kept", ("Insufficient margin", None)),
    ("Testnet orders are off", ("New orders paused", None)),
    ("Max $100", ("Max $100", None)),
    ("the stop 97,000 is not under the entry 96,000", None)])
def test_the_block_s_button_names_what_blocks(why, said):
    assert asset_page.blocked(why) == said


@pytest.mark.real_volatility
def test_the_size_reads_the_kept_daily_candles_and_the_day_just_closed(root, monkeypatch):
    """The seam is the Daily candles' (`chart.volatility_1d`): kept candles through yesterday size the order; without
    the day just closed, nothing (§0ter.1)."""
    import gzip
    import json
    day = 86_400_000
    now = T
    closes = [D(100) + (i % 3) for i in range(60)]
    rows = [[now // day * day - (60 - i) * day, str(c), str(c + 2), str(c - 2), str(c), "1"] for i, c in enumerate(closes)]
    d = root / chart.DAILY_DIR
    d.mkdir()
    (d / "BTC.json.gz").write_bytes(gzip.compress(json.dumps({"coin": "BTC", "rows": rows}).encode()))
    vol = profile._volatility(root, "BTC", now_ms=now)
    assert vol is not None and D("0.03") < vol < D("0.06")
    m = manual.build(coin="BTC", direction="long", entry={"kind": "limit", "price": "100000"}, stop="97000",
                     target="106000", now_ms=T)
    assert profile.attach(root, recs.as_plan(m), now_ms=now)["vol_1d"] == format(vol, "f")
    assert profile._volatility(root, "BTC", now_ms=now + day) is None          # the day just closed not kept


def test_a_volatility_or_a_risk_changed_between_the_quote_and_the_send_asks_to_confirm_again(root, monkeypatch):
    """The quote freezes the size (`quotes.quote`); the send reads the plan again (`profile.attach`): the asset's daily
    move changed since, or the risk forced for the trade, its size changes and nothing is sent as it was."""
    from openinterests.research.momentum_breakout import quotes
    p = plan(root, monkeypatch)
    q, why = quotes.quote(p, book="100000", sz_decimals=5, limit_px="100000", free="1000000", max_leverage=10)
    assert why == "" and q["qty"] == "0.01674"
    assert quotes.sendable(q, p, book="100000", sz_decimals=5, free="1000000", max_leverage=10) == ""
    moved = plan(root, monkeypatch, vol="0.05")                         # its daily move doubled since
    assert quotes.sendable(q, moved, book="100000", sz_decimals=5, free="1000000", max_leverage=10) == \
        "the size at the limit is now 0.00837, not 0.01674"
    forced = plan(root, monkeypatch, forced="80")
    assert "is now 0.02666" in quotes.sendable(q, forced, book="100000", sz_decimals=5, free="1000000",
                                              max_leverage=10)
    gone = plan(root, monkeypatch, vol=None)                            # the day just closed not read yet
    assert quotes.sendable(q, gone, book="100000", sz_decimals=5, free="1000000", max_leverage=10) == \
        tn.VOLATILITY_UNAVAILABLE
