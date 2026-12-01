"""« PLACE ORDER », SIGNED, RE-QUOTED AT ITS PRESS (Vincent, 2026-11-19: « "New price - confirm again" »).

Seen live that day on Testnet: the press placed the leverage and the protections, then the entry's own check refused « The
Testnet ask 7.1055 is above the confirmed limit 7.1041 » and the protections were removed — about 9 s and two cancels for
nothing. Now the press judges the figures the ticket showed BEFORE ANY STEP IS PREPARED, as the trader's own Confirm judges
them (`Service.coter`: the quote shown, sendable as it is on the book read now — `Desk.entry_still`): sendable, they are
sent as today; else the ticket is quoted again on that book — the same order's figures (limit, size, risk, leverage), that
quote is sent; other figures, NOTHING IS SENT: the block shows them as the trader's Confirm shows new ones
(`asset_page._confirm_block`, the lines that changed marked) with Vincent's words, and one press confirms them — which
judges them again at that press. The relay's own checks at the entry's step are unchanged (defence in depth)."""
from __future__ import annotations

import re
import secrets
from decimal import Decimal as D
from email.message import Message

import pytest

from openinterests.account import sessions as SS
from openinterests.orders import relay as RL
from openinterests.account import files as af
from openinterests.app import web_decide
from tests.test_asset_page import scene
from tests.test_orders_desk import B, _as_b, _enabled, _signed_in, rows
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

#: HIS WORDS, EXACTLY (Vincent, 2026-11-19)
WORDS = "New price - confirm again"


def _ready(tmp_path, monkeypatch, draft=None, coin="AVAX", s=None):
    s = s or _signed_in(scene(tmp_path), monkeypatch)
    _enabled(s)
    _as_b(s, s.desk.prepare, coin, draft or {"kind": "market", "stop": "10", "target": "12"})
    v = _as_b(s, s.desk.asset_view, coin)
    return s, v["state"]["figures"]["quote"]


def _press(s, quote, coin="AVAX"):
    """« Place order » as the page sends it (`oiWallet.run`): the relay's prepare of the gesture « enter », by B's session."""
    store = SS.SessionStore(s.root / "press-sessions.json")
    m = Message()
    m["Cookie"] = f"{SS.COOKIE_NAME}={store.open(B, chain_id=42161)}"
    with af.serving(B):
        return s.desk.trading.answer("POST", RL.PREPARE_PATH, {}, {"coin": coin, "gesture": "enter", "quote": quote,
                                                                   "gid": secrets.token_hex(16)}, m, store)


def test_its_words_are_vincent_s_exactly():
    assert web_decide.NEW_PRICE == WORDS
    #: the trader's own block keeps its validated words (§0septies.2)
    assert web_decide.NEW_FIGURES == "New figures — confirm again."


def test_a_press_on_figures_still_sendable_sends_them_as_shown(tmp_path, monkeypatch, sdk_types):
    s, q = _ready(tmp_path, monkeypatch)
    s.tn.book.tick("AVAX", D("10.51"))                       # the ask moved, still within the limit shown
    assert _as_b(s, s.desk.entry_press, "AVAX", q["id"]) == (q["id"], "")
    status, out, _h = _press(s, q["id"])
    assert status == 200 and out.get("id") and out["step"] != "entry"         # its first step prepared, as today
    assert s.hl.sent == []                                                    # prepared, nothing signed yet


def test_a_press_after_the_ask_rose_past_the_limit_sends_nothing_and_shows_the_new_price_to_confirm(
        tmp_path, monkeypatch, sdk_types):
    s, q = _ready(tmp_path, monkeypatch)
    s.tn.book.tick("AVAX", D("10.6"))                        # the ask above the limit shown (10.5 × 1.002)
    status, out, _h = _press(s, q["id"])
    #: NOTHING PREPARED, NOTHING SENT — no leverage, no protection — and no sequence begun
    assert (status, out) == (409, {"say": WORDS}) and s.hl.sent == []
    from openinterests.orders import state as ST
    assert ST.State(s.root, B, "testnet").sequence() is None
    #: THE BLOCK: the trader's Confirm block — its lines from the new quote, those that changed marked, the former struck
    v = _as_b(s, s.desk.asset_view, "AVAX")
    panel, new = v["panel"], v["state"]["quote_full"]
    assert new["id"] != q["id"] and D(new["limit_px"]) > D(q["limit_px"])
    assert f'<div class="why">{WORDS}</div>' in panel
    assert f'data-go="place" data-quote="{new["id"]}">Place order</button>' in panel
    assert 'data-signed="1"' in panel and 'data-requote' not in panel and 'data-go="confirm"' not in panel
    assert re.search(r'<div class="hr chg"><span>Size(?:<button[^>]*>.*?</button>)?</span><b><s>[^<]+</s>', panel)
    assert re.search(r'<div class="hr chg"><span>RR(?:<button[^>]*>.*?</button>)?</span><b><s>[^<]+</s>', panel)
    assert rows(panel)["Risk"].startswith("$")                # sized on the same risk: unmarked when unchanged
    assert rows(panel)["Stop"] == "$10.000" and rows(panel)["Target"] == "$12.000"
    #: SHOWN AGAIN AT ANY REDRAW, never re-quoted under the trader's eyes
    s.tn.book.tick("AVAX", D("10.62"))
    assert _as_b(s, s.desk.asset_view, "AVAX")["state"]["quote_full"]["id"] == new["id"]
    #: ONE PRESS CONFIRMS THEM — judged again at that press: sendable, the sequence begins on them
    status, out, _h = _press(s, new["id"])
    assert status == 200 and out.get("id")
    assert ST.State(s.root, B, "testnet").sequence()["quote"] == new["id"]


def test_the_re_quote_never_loops_one_press_one_quote_and_nothing_sent(tmp_path, monkeypatch, sdk_types):
    s, q = _ready(tmp_path, monkeypatch)
    s.tn.book.tick("AVAX", D("10.6"))
    shown = lambda: dict(_as_b(s, lambda: s.desk._per_account("shown")).get("AVAX") or {})   # noqa: E731
    before = set(shown())
    assert _press(s, q["id"])[:2] == (409, {"say": WORDS})
    first = set(shown()) - before
    assert len(first) == 1                                   # one press, one quote
    (one,) = first
    s.tn.book.tick("AVAX", D("10.7"))                        # moved again before the confirming press
    assert _press(s, one)[:2] == (409, {"say": WORDS}) and s.hl.sent == []
    v = _as_b(s, s.desk.asset_view, "AVAX")
    #: THE FORMER, THE ONE THE BLOCK SHOWED: its figures struck beside the newest
    assert v["state"]["was"]["id"] == one and v["state"]["quote_full"]["id"] not in (one, q["id"])
    assert len(set(shown()) - before) == 2


def test_a_quote_timed_out_with_the_same_figures_is_sent_quoted_again(tmp_path, monkeypatch, sdk_types):
    """The page hidden for more than the quote's time (`SHOWN_KEPT_MS`), the book unchanged: the figures on screen are the
    order's still — sent on a quote of now, never the one timed out, never « New price » over the same figures."""
    s, q = _ready(tmp_path, monkeypatch)
    s.tn.sc.t += web_decide.Desk.SHOWN_KEPT_MS // 1000 + 1
    s.tn.book.tick("AVAX", D("10.5"))
    got, why = _as_b(s, s.desk.entry_press, "AVAX", q["id"])
    assert why == "" and got not in (None, q["id"])
    plan, _ = _as_b(s, s.desk.entry_plan, "AVAX", got)
    assert (plan["qty"], plan["limit"], plan["leverage"]) == (str(q["qty"]), str(q["limit_px"]), q["leverage"])


def test_cancel_gives_the_ticket_back_nothing_sent(tmp_path, monkeypatch, sdk_types):
    s, q = _ready(tmp_path, monkeypatch)
    s.tn.book.tick("AVAX", D("10.6"))
    assert _press(s, q["id"])[:2] == (409, {"say": WORDS})
    v = _as_b(s, s.desk.asset_view, "AVAX")
    assert 'data-go="cancel">Cancel</button>' in v["panel"]
    rev = re.search(r'data-rev="(\d+)"', v["panel"]).group(1)
    #: « Cancel » saves the preparation as it stands (`ui.SIGNED_JS`): the new price forgotten
    _as_b(s, s.desk.prepare, "AVAX", {"base": rev, "page": True})
    v = _as_b(s, s.desk.asset_view, "AVAX")
    assert v["state"]["panel"] == "prepare" and 'data-requote="1"' in v["panel"] and WORDS not in v["panel"]
    assert s.hl.sent == []


def test_a_limit_s_figures_do_not_depend_on_the_book_one_reached_past_its_stop_follows_its_rule(tmp_path, monkeypatch,
                                                                                                 sdk_types):
    s, q = _ready(tmp_path, monkeypatch, {"kind": "limit", "entry": "10.4", "stop": "10", "target": "12"})
    s.tn.book.tick("AVAX", D("10.9"))                        # the book away from the limit: the limit as shown
    assert _as_b(s, s.desk.entry_press, "AVAX", q["id"]) == (q["id"], "")
    s.tn.book.tick("AVAX", D("9.9"))                         # reached, and past its stop: its own refusal, nothing new
    got, why = _as_b(s, s.desk.entry_press, "AVAX", q["id"])
    assert got is None and "stop" in why and why != WORDS
    assert _press(s, q["id"])[0] == 409 and s.hl.sent == []
    assert _as_b(s, s.desk.asset_view, "AVAX")["state"]["panel"] == "prepare"


def test_a_builder_s_market_is_re_quoted_at_its_press_too(tmp_path, monkeypatch, sdk_types):
    """HIP-3 (lot H3): `scpe:SHAU`, its ticket on its dex — the press re-quotes it as Hyperliquid's own markets."""
    from openinterests.market import capture
    from openinterests.app.web_decide import Desk, Sessions
    from tests.manual_scene import Manual
    from tests.test_orders_hip3 import COIN, Builder
    m = Manual(tmp_path, mark="10.5", coin=COIN)
    m.tn.book.max_leverage[COIN] = 3
    capture.append(m.root, {"t_ms": m.now_ms() - 60_000, "ctx": {COIN: ["2000000", "10.5", "10.5", "-0.00001", "5e7"]},
                            "prev_day": {COIN: "10"}})
    m.desk = Desk(m.tn.sc.service, Sessions(m.root / "sessions.json", clock=lambda: m.tn.sc.t))
    _signed_in(m, monkeypatch)
    m.hl = m.desk.trading.hl = Builder()
    m.hl.withdrawable, m.hl.main = "1000.0", "0.0"
    s, q = _ready(tmp_path, monkeypatch, coin=COIN, s=m)
    s.tn.book.tick(COIN, D("10.6"))
    assert _as_b(s, s.desk.entry_press, COIN, q["id"]) == (None, WORDS)
    v = _as_b(s, s.desk.asset_view, COIN)
    assert f'<div class="why">{WORDS}</div>' in v["panel"] and v["state"]["quote_full"]["leverage"] <= 3
    assert m.hl.sent == []


def test_the_trader_s_confirm_block_is_unchanged(tmp_path, monkeypatch, sdk_types):
    """The trader's path, byte for byte (mandate §6.7): its block's press « confirm », no line of the signed path."""
    from openinterests.app import asset_page
    q = {"id": "q" * 8, "limit_px": "10.52", "qty": "1.9", "book": "10.5", "risk_usd": "0.99", "leverage": 3}
    state = {"coin": "AVAX", "plan_id": "p1", "quote_full": q, "panel": "confirming",
             "trade": {"direction": "long", "kind": "market", "stop": "10", "target": "12"}}
    html = asset_page.confirm_panel(state)
    assert f'data-go="confirm" data-quote="{q["id"]}">Place order</button>' in html
    assert "data-signed" not in html and 'class="why"' not in html


# -- a new price at the entry's own step, its protections placed (framing 66, revision 3) --------------------------------


class _Page:
    """THE PAGE'S LOOP AS `oiWallet.run` RUNS IT, by B's one session: the next step — the one its last relay answered
    prepared, else prepared now —, fetched by the signer (refused: asked again), signed, relayed; a wait, waited."""

    def __init__(self, s):
        self.s, self.store = s, SS.SessionStore(s.root / "page-sessions.json")
        self.cookie = Message()
        self.cookie["Cookie"] = f"{SS.COOKIE_NAME}={self.store.open(B, chain_id=42161)}"
        self.gid, self.pending = secrets.token_hex(16), None
        s.desk.trading._recover_l1 = lambda p, sig: p["agent"]          # the signer's signature, its agent's

    def post(self, path, body):
        with af.serving(B):
            return self.s.desk.trading.answer("POST", path, {}, body, self.cookie, self.store)[:2]

    def prepare(self, quote):
        return self.post(RL.PREPARE_PATH, {"coin": "AVAX", "gesture": "enter", "quote": quote, "gid": self.gid})[1]

    def fetch(self, ident):
        origin = Message()
        origin["Origin"] = self.s.desk.trading.signer
        return self.s.desk.trading.answer("GET", RL.PREPARED_PATH, {"id": [ident]}, {}, origin, self.store)[0]

    def relay(self, ident):
        return self.post(RL.RELAY_PATH, {"id": ident, "signature": {"r": "0x1", "s": "0x1", "v": 27}})[1]

    def until(self, quote, step=None, before_relay=None):
        """The loop until the gesture ends — or until its step `step` is prepared, kept for the next call."""
        x = self.pending or self.prepare(quote)
        self.pending = None
        for _ in range(24):
            if x.get("done") or not (x.get("id") or x.get("wait")):
                return x
            if x.get("wait"):
                self.s.tn.sc.t += x["wait"] / 1000 + 1
                x = self.prepare(quote)
                continue
            if step and x.get("step") == step:
                self.pending = x
                return x
            if self.fetch(x["id"]) != 200:
                x = self.prepare(quote)
                continue
            if before_relay:
                before_relay()
                before_relay = None
            r = self.relay(x["id"])
            x = r if r.get("id") or r.get("done") or r.get("wait") else self.prepare(quote)
        raise AssertionError("no end")


def _cancels(s):
    return [p["action"]["cancels"] for p in s.hl.sent if p["action"]["type"] == "cancel"]


@pytest.mark.parametrize("at", ("the signer's fetch", "the relay"))
def test_a_new_price_at_the_entry_s_step_removes_its_protections_in_one_cancel_and_shows_the_new_figures(
        tmp_path, monkeypatch, sdk_types, at):
    """Framing 66, revision 3 (Testnet, 2026-11-23: « The Testnet ask 7.0365 is above the confirmed limit 7.0352 »,
    12.5 s, two removals of 2 s each): the ask past the confirmed limit between the protections and the IOC — the IOC never
    sent; the stop and the Target the sequence placed removed in ONE cancel, read back gone; the gesture ends on « New price
    - confirm again », the ticket quoted again on the book of now (`Desk._requoted`), never an orphan protection."""
    from openinterests.orders import state as ST
    s, q = _ready(tmp_path, monkeypatch)
    page = _Page(s)
    x = page.until(q["id"], step="entry")                    # the leverage, then its stop and Target, placed
    assert sorted(o["tpsl"] for o in s.hl.resting.values()) == ["sl", "tp"]

    def moved():
        s.tn.book.tick("AVAX", D("10.6"))                    # the ask above the limit (10.5 × 1.002)
    if at == "the signer's fetch":
        moved()
        out = page.until(q["id"])
    else:
        out = page.until(q["id"], before_relay=moved)
    assert x["step"] == "entry" and out == {"done": True, "say": WORDS}
    assert not any(p["action"]["type"] == "order" and p["action"]["grouping"] == "na" for p in s.hl.sent)
    (cancel,) = _cancels(s)
    assert len(cancel) == 2 and s.hl.resting == {} and s.hl.position == 0
    assert ST.State(s.root, B, "testnet").sequence() is None
    #: THE TICKET REDRAWN AT THE PRICE OF NOW, AS AT THE PRESS: its new figures, their one press
    v = _as_b(s, s.desk.asset_view, "AVAX")
    new = v["state"]["quote_full"]
    assert f'<div class="why">{WORDS}</div>' in v["panel"] and D(new["limit_px"]) > D(q["limit_px"])
    assert f'data-go="place" data-quote="{new["id"]}">Place order</button>' in v["panel"]


def test_a_price_past_the_limit_then_back_during_the_requote_still_asks_to_confirm_again(tmp_path, monkeypatch, sdk_types):
    """Codex adversarial review of 53f47239 [medium]: the ask past the limit at the entry's check, then back to the figures
    confirmed while the ticket is quoted again (`same_order`) — the gesture still ends on « New price - confirm again »,
    the ticket of now kept to be confirmed, never the raw « above the confirmed limit »."""
    s, q = _ready(tmp_path, monkeypatch)
    s.tn.book.tick("AVAX", D("10.6"))                        # past the limit at the entry's check
    preparation = s.desk._preparation

    def back(coin):
        s.tn.book.tick("AVAX", D("10.5"))                    # back while the ticket is quoted again
        return preparation(coin)
    monkeypatch.setattr(s.desk, "_preparation", back)
    assert _as_b(s, s.desk.entry_still, "AVAX", q["id"]) == WORDS
    v = _as_b(s, s.desk.asset_view, "AVAX")
    assert f'<div class="why">{WORDS}</div>' in v["panel"] and v["state"]["quote_full"]["id"] != q["id"]
    assert f'data-go="place" data-quote="{v["state"]["quote_full"]["id"]}">Place order</button>' in v["panel"]


def test_a_cancel_of_both_protections_refused_in_part_removes_the_rest_next(tmp_path, monkeypatch, sdk_types):
    """Framing 65's rule, kept (framing 66, revision 3: « Retrait en une annulation dont une partie échoue »): read back,
    what one cancel left is removed by the next — never an orphan protection."""
    s, q = _ready(tmp_path, monkeypatch)
    page = _Page(s)
    page.until(q["id"], step="entry")
    s.hl.keep_cancel = {next(k for k, o in s.hl.resting.items() if o["tpsl"] == "tp")}
    exchange = s.hl.exchange

    def once(p):
        got = exchange(p)
        if p["action"]["type"] == "cancel":
            s.hl.keep_cancel = set()                         # refused once, the next one goes through
        return got
    s.hl.exchange = once
    s.tn.book.tick("AVAX", D("10.6"))
    assert page.until(q["id"]) == {"done": True, "say": WORDS}
    assert [len(c) for c in _cancels(s)] == [2, 1] and s.hl.resting == {} and s.hl.position == 0
