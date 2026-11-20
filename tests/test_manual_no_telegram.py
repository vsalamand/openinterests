"""NO TELEGRAM MESSAGE FOR A MANUAL TRADE (arbitrage A, ratified by Vincent 2026-11-02; manual trade process mandate,
revision 6, §0quinquies.10, lot 4): neither a card nor its follow — the order sent, filled, protected, the Target sale,
the exit —; its follow is read on its asset's page. Every trade's critical alert (« ⚠️ ») is also noted on it as an anomaly its pages show; on Testnet the process
keeps every message of the trader from Telegram (§0septies.6, `test_momentum_trader_messages`). On the
Testnet double."""
from __future__ import annotations

from tests.manual_scene import Manual
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def test_a_manual_trade_from_its_order_to_its_exit_says_nothing_on_telegram(tmp_path, sdk_types):
    s = Manual(tmp_path, mark="10.5")
    m = s.create(kind="limit", price="10.2", stop="10", target="12")
    s.confirm(m)
    s.tn.cycle(dt=2)
    s.fill_at("10.2")
    s.fill_at("12.1")
    assert s.log("closed")
    assert s.tn.sent == [] and s.tn.edits == []


def test_a_critical_alert_is_noted_on_its_trade_and_kept_from_telegram_on_testnet(tmp_path, sdk_types):
    """Vincent, 2026-11-03 (manual trade mandate §0septies.6): « Telegram : recommandations uniquement sur Testnet. Les
    anomalies des trades restent visibles dans Trade et Positions. » A critical alert is noted once on its trade, as an
    anomaly its pages show; the trader hands it to its `send` as on Mainnet, and on Testnet the process's `send` keeps it
    from Telegram (`test_momentum_trader_messages`)."""
    s = Manual(tmp_path, mark="10.5")
    m = s.create(kind="limit", price="10.2", stop="10", target="12")
    line, _q = s.confirm(m)
    tr = s.tn.trader
    assert tr._say(f"{line['intention_id']}:unprotected", "⚠️ <b>#1 AVAX · no stop resting</b>", alert=True) is True
    [a] = s.log("anomaly")
    assert (a["intention_id"], a["key"], a["text"]) == (line["intention_id"], f"{line['intention_id']}:unprotected",
                                                          "#1 AVAX · no stop resting")
    #: the same anomaly said again is noted once
    tr._say(f"{line['intention_id']}:unprotected", "⚠️ <b>#1 AVAX · no stop resting</b>", alert=True)
    assert len(s.log("anomaly")) == 1
    assert tr._say(f"{line['intention_id']}:exit", "<b>#1 AVAX · Closed</b>") is False      # its follow: never


def test_the_anomaly_is_shown_dated_on_trade_and_positions(tmp_path, sdk_types):
    """Where Telegram no longer says it: on the trade's panel of its asset's page and on its row in Positions, dated."""
    import re
    from openinterests.research.momentum_breakout import trader as T
    from openinterests.app import trades, ui
    from tests.test_asset_page import _confirmed, scene
    s = scene(tmp_path)
    plan = _confirmed(s)
    ident = next(iter(s.desk._proposal(s.desk._plan(plan)) for _ in [0]))["intention_id"]
    s.tn.trader._say(f"{ident}:target_again_failed:3", "⚠️ <b>#1 AVAX · Target sale not resting · NOT placed again</b>",
                     alert=True)
    [(at, said)] = T.anomalies(s.root)[ident]
    assert said == "#1 AVAX · Target sale not resting · NOT placed again"
    panel = s.desk.asset_page("avax").split('id="oiprep"')[1].split('<div class="dpos">')[0]
    assert f"{ui.paris(at)} · #1 AVAX · Target sale not resting · NOT placed again" in re.sub(r"<[^>]+>", "", panel)
    fiche = s.desk._plan(plan)
    body = trades.positions_body([dict(fiche, status="active", execution={"state": "declared",
                                                                          "declared": {"at": "2026-11-03T19:00:00Z", "entry_price": "10.2", "size": "250"}})],
                                 marks={}, capture=None, anomalies=T.anomalies(s.root))
    assert f"{ui.paris(at)} · #1 AVAX · Target sale not resting · NOT placed again" in re.sub(r"<[^>]+>", "", body)
