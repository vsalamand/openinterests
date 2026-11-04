"""ONE MESSAGE PER TRADE, IN PRODUCTION (Vincent, 2026-10-06, SUI #17).

The trader edits the trade's one message at each stage (`trader._cycle`), but
the process wired a `send` that returned nothing and no `edit`: every stage
went out as a new message — four for SUI #17. The tests passed on a send that
returned ids. Here the process's own wiring talks to the strict Telegram
double, which refuses to edit a message it never sent.

A TRADE WHOSE MESSAGES WENT OUT BEFORE THE FIX has no message id recorded:
nothing is edited retroactively; its next stage, if any, is a new message.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

from tests.l4_telegram_double import TelegramDouble
from tests.momentum_v3_example import PID
from tests.test_momentum_testnet_trader import TN, opened
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

ROOT = Path(__file__).resolve().parents[1]


def _script():
    spec = importlib.util.spec_from_file_location(
        "momentum_trader", ROOT / "scripts" / "machine" / "momentum_trader.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Wired(TN):
    """The scene with the process's own message wiring on the strict double."""

    def __init__(self, tmp_path, **kw):
        self.tg = TelegramDouble(jeton="t", chat=1)
        self.send_fn, self.edit_fn = _script().messages(self.tg, "t", 1)
        super().__init__(tmp_path, **kw)

    def new_trader(self):
        trader = super().new_trader()
        trader.send, trader.edit = self.send_fn, self.edit_fn
        return trader


class Linked(Wired):
    """The scene with the dashboard's address: each proposal names its trade's page."""

    def notify(self):
        from openinterests.research.momentum_breakout import notify as nt
        from tests.test_momentum_notify import CHAT, JETON
        return nt.Notifier(root=self.sc.root, approval_dir=self.sc.approval,
                           transport=self.sc.double, jeton=JETON, chat=CHAT,
                           clock=lambda: self.sc.t, testnet_info=self.book.http,
                           dashboard_url="http://h:8787").run()


def test_a_trade_s_stages_edit_its_one_message(tmp_path, sdk_types):
    tn = Wired(tmp_path)
    tn.notify()
    tn.confirm()
    tn.cycle(dt=2)
    assert tn.held() == 361
    [(mid, msg)] = tn.tg.envoyes.items()
    assert "Position open" in msg["text"] and "· sell <b>361</b> ✓" in msg["text"]
    assert tn.tg.appels.count("send_message") == 1
    assert tn.tg.appels.count("edit_message_text") >= 2
    ids = {l["message_id"] for l in tn.log("message") if l.get("message_id") is not None}
    assert ids == {mid}


def test_a_trade_sent_before_the_fix_is_never_edited_retroactively(tmp_path, sdk_types):
    tn = Wired(tmp_path)
    tn.notify()
    tn.confirm()
    #: THE TRADE'S FIRST MESSAGE went out with the former wiring: no id kept
    tn.trader.send = lambda text: tn.tg.send_message("t", 1, text, html=True) and None
    tn.trader.edit = None
    tn.cycle(dt=2)
    first = [l for l in tn.log("message") if l.get("state") == "sent"]
    assert first and all(l.get("message_id") is None for l in first)
    sent = len(tn.tg.envoyes)
    #: the process restarts on the new wiring; the trade goes on to its exit
    tn.restart()
    tn.trader.send, tn.trader.edit = tn.send_fn, tn.edit_fn
    tn.tick("3.17")
    for _ in range(3):
        tn.cycle()
    assert "edit_message_text" not in tn.tg.appels[tn.tg.appels.index("send_message"):][:sent]
    assert any("Closed · Stop" in m["text"] for m in tn.tg.envoyes.values())
    #: every edit landed on a message the double sent (it refuses any other)
    assert all(a in ("send_message", "edit_message_text") for a in tn.tg.appels)


def test_the_process_hands_the_trader_both_verbs(tmp_path, sdk_types):
    from tests.momentum_testnet_double import ACCOUNT, Book
    from openinterests.research.machine.wiring import _CloidSigner
    script = _script()
    book = Book()
    tg = TelegramDouble(jeton="t", chat=1)
    env = {"OI_MOMENTUM_DIR": str(tmp_path / "m"), "OI_APPROVAL_DIR": str(tmp_path / "a"),
           "OI_TG_TOKEN_AGENT": "t", "OI_TG_CHAT_AGENT": "1", "HL_ACCOUNT_ADDRESS": ACCOUNT, "OI_NETWORK": "testnet"}
    trader = script.build(env, telegram=tg, signer=_CloidSigner(book.signer), http=book.http)
    try:
        mid = trader.send("<b>x</b>")
        assert isinstance(mid, int) and trader.edit is not None
        trader.edit(mid, "<b>y</b>")
        #: ON TESTNET, KEPT FROM TELEGRAM (§0septies.6): both verbs wired, nothing sent
        assert tg.envoyes == {}
    finally:
        trader.close()


def test_the_trade_s_message_links_its_page_as_the_card_named_it(tmp_path, sdk_types):
    """« View position » opens the trade's page — the address the proposal carries."""
    tn = Linked(tmp_path)
    tn.notify()
    tn.confirm()
    tn.cycle(dt=2)
    [msg] = tn.tg.envoyes.values()
    assert msg["text"].endswith('<a href="http://h:8787/trade/1">View position ›</a>')
    tn.tick("3.17")
    for _ in range(3):
        tn.cycle()
    [end] = [m for m in tn.tg.envoyes.values() if "Closed · Stop" in m["text"]]
    assert end["text"].endswith('<a href="http://h:8787/trade/1">View trade ›</a>')


def test_a_testnet_trade_is_one_telegram_object(tmp_path, sdk_types):
    """« Un objet par trade » (2026-10-06): the trader's message is the trade's; the card
    it was decided on is not turned into a second « Position open »."""
    tn = Wired(tmp_path)
    tn.notify()
    tn.confirm()
    tn.cycle(dt=2)
    card = tn.sc.card(PID)
    before = tn.sc.double.envoyes[card]["text"]
    tn.sc.t += 60
    out = tn.notify()
    assert "positions" not in out and tn.sc.double.envoyes[card]["text"] == before
    assert not any("Position open" in v["text"] for v in tn.sc.double.envoyes.values())
    assert sum("Position open" in v["text"] for v in tn.tg.envoyes.values()) == 1


def test_one_telegram_object_per_trade_from_the_order_to_the_exit(tmp_path, sdk_types):
    """« Un seul objet Telegram par trade » proved over the whole trade (review of #743,
    2026-10-06): after each stage — the order sent, the fill and its protection, the
    Target sale placed, the exit — the trade has ONE message (edited), and the card it
    was decided on is not turned into a second one. The Target sells the whole position
    (Vincent, 2026-10-07): it is the exit."""
    tn = Wired(tmp_path)
    tn.notify()
    card = None

    def objects():
        nonlocal card
        card = card or tn.sc.card(PID)
        trade = [m for m in tn.tg.envoyes.values() if "#1 COINA" in m["text"]]
        cards = [m for k, m in tn.sc.double.envoyes.items() if k == card and "Position" in m["text"]]
        return len(trade), len(cards)
    tn.confirm()
    tn.cycle(dt=2)                                      # sent, filled, protected, Target sale placed
    assert objects() == (1, 0) and tn.held() == 361
    tn.notify()
    assert objects() == (1, 0)
    tn.tick("3.62")                                     # the Target sells it all
    for _ in range(3):
        tn.cycle()
    tn.notify()
    assert tn.held() == 0 and objects() == (1, 0)
    [msg] = [m for m in tn.tg.envoyes.values() if "#1 COINA" in m["text"]]
    assert "Closed · Target" in msg["text"] and "Net <b>" in msg["text"] and "funding $0.00" in msg["text"]


def test_an_exit_whose_edit_fails_is_said_apart_never_lost(tmp_path, sdk_types):
    tn = Linked(tmp_path)
    tn.notify()
    tn.confirm()
    tn.cycle(dt=2)

    def refused(mid, text):
        raise RuntimeError("Telegram unreachable")
    tn.trader.edit = refused
    tn.tick("3.17")
    for _ in range(3):
        tn.cycle()
    assert tn.held() == 0
    ends = [m for m in tn.tg.envoyes.values() if "Closed · Stop" in m["text"]]
    assert len(ends) == 1                               # said apart, once
    assert ends[0]["text"].endswith('<a href="http://h:8787/trade/1">View trade ›</a>')


def test_the_ask_and_the_limit_stay_in_the_trader_s_log(tmp_path, sdk_types):
    """The trade's message shows the ask read and the limit sent only while the order
    leaves; the trader's log keeps them (2026-10-04's three prices) — the order pages
    are gone (Vincent, 2026-10-07)."""
    from openinterests.research.momentum_breakout import testnet
    tn = Wired(tmp_path)
    tn.notify()
    tn.confirm()
    tn.cycle(dt=2)
    f = tn.sc.store.load(PID)
    sent = testnet.by_intention(list(tn.log()))[f["approval"]["intention_id"]]
    assert (sent["ask"], sent["limit"]) == ("3.45", "3.4569")

def test_on_testnet_the_process_keeps_every_trade_message_from_telegram():
    """Vincent, 2026-11-03 (manual trade mandate §0septies.6): « Telegram : recommandations uniquement sur Testnet » —
    review of 726a5543: a strategy's alert still left through `_say`. On Testnet the process's two verbs write to the
    trader's journal, whatever the trade's origin; on Mainnet they send as before."""
    m = _script()
    tg = TelegramDouble(jeton="t", chat=1)
    send, edit = m.messages_for("testnet", tg, "t", 1)
    first = send("⚠️ <b>#7 SUI · Target sale not resting</b>")
    edit(first, "<b>#7 SUI · Filled</b>")
    assert first != send("<b>#7 SUI · Order sent</b>") and tg.envoyes == {}
    send, edit = m.messages_for("mainnet", tg, "t", 1)
    sent = send("<b>#7 SUI · Order sent</b>")
    assert [x["text"] for x in tg.envoyes.values()] == ["<b>#7 SUI · Order sent</b>"] and sent in tg.envoyes


def test_a_strategy_trade_s_critical_alert_is_an_anomaly_on_its_trade(tmp_path, sdk_types):
    tn = opened(tmp_path)
    ident = tn.trader._trades()[0]["ident"]
    assert tn.trader._say(f"{ident}:unprotected", "⚠️ <b>#1 COINA · no stop resting</b>", alert=True) is True
    [a] = tn.log("anomaly")
    assert (a["intention_id"], a["text"]) == (ident, "#1 COINA · no stop resting")
