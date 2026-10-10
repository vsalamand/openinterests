"""LOT 3 OF THE ACTIVATION MANDATE: the recommendations on the Screener — a row by market,
the strategy's name, its page — and in Telegram — one card each, sent once, with no button
(a message is not an order, proof 7); the risk on the reference amount a dated estimate."""
from __future__ import annotations

import json

import pytest

from openinterests.research import recommendations as recs
from openinterests.research import recommendations_notify as rn
from openinterests.research.momentum_breakout import ui

NOW = 1791_500_000_000


def rec(coin="AVAX", side="long", valid=NOW + 3_600_000, **over):
    r = {"schema": "strategy-recommendation/1", "id": f"fade--{coin}-1791496800000", "issued_at": "2026-10-09T12:00:30.000Z",
         "close": "2026-10-09T12:00:00.000Z", "strategy": {"id": "fade", "name": "Divergence fade", "version": 1,
                                                          "sha256": "3f2a9c41aa" + "0" * 54},
         "network": "mainnet", "instrument": coin, "direction": side,
         "entry": {"reference_price": "11.18", "worst_entry": "11.295", "how": "the close of the signal candle"},
         "stop": "10.933", "target": {"price": "12.019", "kind": "2 R"}, "valid_until": "2026-10-10T12:00:00.000Z",
         "valid_until_ms": valid, "risk": {"base": "reference", "base_amount": "500", "base_set_at": "2026-10-02T10:00:00.000Z",
                                          "estimate": True, "per_plan": "0.01", "size": "13.81", "loss": "5.00"},
         "beyond_limits": [], "verdicts": [], "status": "open", "events": []}
    r.update(over)
    return r


def write(root, *rs):
    d = root / recs.DIR
    d.mkdir(parents=True, exist_ok=True)
    for r in rs:
        (d / f"{r['id']}.json").write_text(json.dumps(r))


def test_the_screener_shows_each_open_one_by_strategy_name_with_its_page(tmp_path):
    write(tmp_path, rec(), rec("DOGE", valid=NOW - 1), rec("SOL", "short", id="fade--SOL-1"))
    open_ = recs.open_ones(tmp_path, NOW)
    assert [r["instrument"] for r in open_] == ["AVAX", "SOL"]                 # the expired one gone
    files = ui.pages([], scan=None, capture=None, testnet_marks={}, now_ms=NOW, positions_html="", recommendations=open_)
    home = files["screener.html"]
    assert home.count('data-kind="recommendation"') == 2 and "Divergence fade" in home
    assert 'href="rec-fade--AVAX-1791496800000.html"' in home and 'class="pill short">Short' in home
    page = files["rec-fade--AVAX-1791496800000.html"]
    for want in ("Max buy", "11.295", "10.933", "12.019 · 2 R", "2.0 R", "1 % · est. $5.00 on $500 ref · set 2026-10-02", "v1 · 3f2a9c41aa00"):
        assert want in page, want
    #: THE EXECUTION MANDATE (lot 3): no button on the Markets row; the page carries the live decision
    #: panel, whose buttons the desk shows only for a Testnet order it can take
    assert "Approve" not in home and 'id="oidecide" data-plan="fade--AVAX-1791496800000"' in page


def test_no_recommendation_leaves_the_screener_as_it_was(tmp_path):
    bare = ui.pages([], scan=None, capture=None, testnet_marks={}, now_ms=NOW, positions_html="")
    assert bare == ui.pages([], scan=None, capture=None, testnet_marks={}, now_ms=NOW, positions_html="", recommendations=[])


def test_each_card_sent_once_without_any_button(tmp_path):
    write(tmp_path, rec(), rec("SOL", "short", id="fade--SOL-1"))
    payloads = []
    sender = lambda token, chat, text, **kw: payloads.append({"token": token, "chat": chat, "text": text, **kw})  # noqa: E731
    assert sorted(rn.send_new(tmp_path, token="t", chat=1, now_ms=NOW, sender=sender)) == ["fade--AVAX-1791496800000", "fade--SOL-1"]
    assert rn.send_new(tmp_path, token="t", chat=1, now_ms=NOW, sender=sender) == []          # never twice
    assert all(set(p) == {"token", "chat", "text"} for p in payloads)                         # no reply_markup
    avax = next(p["text"] for p in payloads if "AVAX" in p["text"])
    assert avax.splitlines()[:2] == ["<b>AVAX</b> · Long · Divergence fade",
                                                    "Max buy 11.295 · Stop 10.933 · Target 12.019 · 2.0 R"]
    assert "est. $5.00 on $500 ref" in avax and "Rules v1 · 3f2a9c41" in avax


def test_the_card_goes_through_send_message_which_sets_no_buttons():
    import inspect
    from openinterests.notify import telegram
    src = inspect.getsource(telegram.send_message)
    assert "reply_markup" not in src and "sendMessage" in src
    #: THE EXECUTION MANDATE (ratified 2026-10-10) makes `recommendations.py` the circuit's input (its
    #: plan view names the attempt's intention): the old card sender alone keeps this guard; the
    #: engine keeps its own (`test_no_order_path_a_message_is_not_an_order`)
    mine = inspect.getsource(rn)
    for banned in ("reply_markup", "inline_keyboard", "/exchange", "intention", "trader", "hl_transport"):
        assert banned not in mine, banned


def test_the_script_refuses_without_its_settings_and_sends_nothing_now(tmp_path):
    """Since 2026-10-10 the lists and cards go through Momentum's validated path, sent by the
    notifier each minute (`recommendations_telegram`): the old minimal card is never sent."""
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location("rns", Path(__file__).resolve().parents[1] / "scripts" / "machine" / "recommendations_notify.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    assert m.main([], {"OI_MOMENTUM_DIR": str(tmp_path)}) == 2
    write(tmp_path, rec())
    got = []
    assert m.main([], {"OI_MOMENTUM_DIR": str(tmp_path), "OI_TG_TOKEN_AGENT": "t", "OI_TG_CHAT_AGENT": "7"},
                  clock=lambda: NOW / 1000, sender=lambda *a, **k: got.append(a)) == 0
    assert got == []
