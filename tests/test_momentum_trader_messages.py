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
    assert tn.held() == 370
    [(mid, msg)] = tn.tg.envoyes.items()
    assert "Position open" in msg["text"] and "· sell <b>123</b> ✓" in msg["text"]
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
           "OI_TG_TOKEN_AGENT": "t", "OI_TG_CHAT_AGENT": "1", "HL_ACCOUNT_ADDRESS": ACCOUNT}
    trader = script.build(env, telegram=tg, signer=_CloidSigner(book.signer), http=book.http)
    try:
        mid = trader.send("<b>x</b>")
        assert isinstance(mid, int) and trader.edit is not None
        trader.edit(mid, "<b>y</b>")
        assert tg.envoyes[mid]["text"] == "<b>y</b>"
    finally:
        trader.close()


def test_the_trade_s_message_links_its_page_as_the_card_named_it(tmp_path, sdk_types):
    """« View position » opens the trade's page — the address the proposal carries."""
    tn = Linked(tmp_path)
    tn.notify()
    tn.confirm()
    tn.cycle(dt=2)
    [msg] = tn.tg.envoyes.values()
    assert msg["text"].endswith('<a href="http://h:8787/momentum-breakout/coina/trade/1">View position ›</a>')
    tn.tick("3.17")
    for _ in range(3):
        tn.cycle()
    [end] = [m for m in tn.tg.envoyes.values() if "Closed · Stop" in m["text"]]
    assert end["text"].endswith('<a href="http://h:8787/momentum-breakout/coina/trade/1">View trade ›</a>')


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
    Target sale placed, a third sold, the exit — the trade has ONE message (edited), and
    the card it was decided on is not turned into a second one."""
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
    assert objects() == (1, 0) and tn.held() == 370
    tn.notify()
    assert objects() == (1, 0)
    tn.tick("3.62")                                     # a third sold at the Target
    tn.cycle()
    assert tn.held() == 247 and objects() == (1, 0)
    [msg] = [m for m in tn.tg.envoyes.values() if "#1 COINA" in m["text"]]
    assert "a third sold" in msg["text"]
    tn.tick("3.17")                                     # the stop takes the rest
    for _ in range(3):
        tn.cycle()
    tn.notify()
    assert tn.held() == 0 and objects() == (1, 0)
    [msg] = [m for m in tn.tg.envoyes.values() if "#1 COINA" in m["text"]]
    assert "Closed · Stop" in msg["text"] and "Result" in msg["text"]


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
    assert ends[0]["text"].endswith('<a href="http://h:8787/momentum-breakout/coina/trade/1">View trade ›</a>')


def test_the_ask_and_the_limit_stay_on_the_entry_order_s_page(tmp_path, sdk_types):
    """The trade's message shows the ask read and the limit sent only while the order
    leaves; the entry order's page keeps them, beside the fill (2026-10-04's three prices)."""
    from openinterests.research.momentum_breakout import market, testnet, trades
    tn = Wired(tmp_path)
    tn.notify()
    tn.confirm()
    tn.cycle(dt=2)
    f = tn.sc.store.load(PID)
    log = [l for l in tn.log()]
    sent = testnet.by_intention(log)[f["approval"]["intention_id"]]
    assert (sent["ask"], sent["limit"]) == ("3.45", "3.45")
    orders = market.orders_of(market.read_lines(tn.p["journal"]), f, entry_avg="3.45")
    entry = next(o for o in orders if o["intent"] == "open")
    page = trades.order_page(f, entry, [], candles=[], trade_file="/x", sent=sent)
    assert "<div>Ask read</div><div></div><div class=\"r\">$3.4500</div>" in page
    assert "<div>Limit sent</div><div></div><div class=\"r\">≤ $3.4500</div>" in page
