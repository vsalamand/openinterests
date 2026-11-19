"""LOT 3 OF THE EXECUTION MANDATE — Approve then Confirm on a recommendation, through the real approval
service: a Testnet order proposal of a recommendation opens its card with Approve (the strategy named
first, « Testnet order »), Approve shows the confirmation screen (the order at the Testnet price read
now, the strategy named first), Confirm writes ONE decision; Approve is refused while Testnet's price
is above the worst entry; a recommendation that is not an order keeps no button. No order is sent: the
trader consumes recommendations at lot 4."""
from __future__ import annotations

import json

from openinterests.research import recommendations_telegram as rt
from openinterests.research.machine.l4 import registry
from openinterests.research.machine.l4 import service as S
from openinterests.research.momentum_breakout import telegram as tg
from openinterests.research.momentum_breakout import trader
from openinterests.research.paper.model import utc
from tests.l4_telegram_double import TelegramDouble
from tests.test_recommendations_telegram import CHAT, JETON, NOW_S, SOL, URL
from tests.profile_scene import allocated_at as _allocated_at

OPEN = {"open": True, "account": "0x" + "a" * 40}


def capture_at(root, t_ms, **marks):
    """The capture's Mainnet marks, as `capture.latest` reads them."""
    import gzip
    from openinterests.market import capture
    root.mkdir(parents=True, exist_ok=True)
    with gzip.open(root / f"{capture.PREFIX}{capture._day(t_ms)}{capture.SUFFIX}", "at") as f:
        f.write(json.dumps({"t_ms": t_ms, "ctx": {c: [None, m, None, None, "1e7"] for c, m in marks.items()}}) + "\n")


class Scene:
    def __init__(self, tmp_path, *, mark="110.20", state=OPEN, rec=SOL):
        self.t = NOW_S
        self.root, self.approval = tmp_path / "m", tmp_path / "a"
        self.approval.mkdir(parents=True)
        capture_at(self.root, NOW_S * 1000 - 60_000, SOL="110.25")
        (self.root / "recommendations").mkdir(parents=True)
        (self.root / "recommendations" / f"{rec['id']}.json").write_text(json.dumps(rec))
        #: ITS VERSION IN SERVICE, as the register must say for any order (Vincent, 2026-10-15)
        from tests.in_service_scene import in_service
        in_service(self.root, rec["strategy"], direction=rec["direction"])
        p = trader.paths(self.root)["state"]
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"at_ms": NOW_S * 1000, **state}))
        _allocated_at(self.root, "500", "2026-09-29T18:51:36.375Z")
        from tests.profile_scene import set_profile
        set_profile(self.root, "500")
        self.mark = mark
        self.double = TelegramDouble(jeton=JETON, chat=CHAT)
        info = self.info
        self.service = S.Service({"jeton": JETON, "chat": CHAT, "approbateur": CHAT, "repertoire": str(self.approval),
                                  "momentum": str(self.root)}, transport=self.double, now=lambda: utc(self.t),
                                 testnet_info=info)
        rt.Notifier(root=self.root, approval_dir=self.approval, transport=self.double, jeton=JETON, chat=CHAT,
                    now_ms=self.t * 1000, url=URL, testnet_info=info).run()
        self.n = 0

    def info(self, body):
        meta = {"universe": [{"name": "SOL", "szDecimals": 2, "maxLeverage": 10, "marginTableId": 10}]}
        if body["type"] == "l2Book":                                     # the book at the mark, one tick each side
            return {"levels": [[{"px": self.mark}], [{"px": self.mark}]]}
        if body["type"] == "clearinghouseState":                         # the free margin the quote's leverage reads
            return {"withdrawable": "1000"}
        return meta if body["type"] == "meta" else (meta, [{"markPx": self.mark}])

    def proposal(self):
        return next(l for l in registry.read(self.approval / "intentions.jsonl")["lines"] if l.get("event") == "proposée")

    def tap(self, gesture, message_id):
        self.n += 1
        p = self.proposal()
        appui = {"id": f"a{self.n}", "from": {"id": CHAT}, "message": {"message_id": message_id, "chat": {"id": CHAT}},
                 "data": f"{gesture}:{p['nonce']}"}
        return self.service.traiter({"update_id": self.n, "callback_query": appui})

    def card(self):
        line = registry.read(self.approval / "cartes.jsonl")["lines"][-1]
        return line["message_id"], self.double.envoyes[line["message_id"]]


def test_approve_then_confirm_on_a_recommendation_writes_one_decision(tmp_path):
    s = Scene(tmp_path)
    assert s.proposal()["network"] == "testnet"
    s.tap("o", s.proposal()["message_id"])
    mid, card = s.card()
    assert card["text"].splitlines()[:2] == ["<b>Ttttt</b>", "<b>#1 SOL · 🟢 Long</b> · Testnet order"]
    assert [b["text"] for b in card["reply_markup"]["inline_keyboard"][0]] == ["Review order", "Reject"]
    s.tap("a", mid)
    text = s.double.envoyes[mid]["text"]
    assert text.splitlines()[:2] == ["<b>Ttttt</b>", "<b>Confirm #1 SOL?</b> · Testnet order"]
    assert [b["text"] for b in s.double.envoyes[mid]["reply_markup"]["inline_keyboard"][0]] == ["Place order", "Reject"]
    s.tap("c", mid)
    decisions = [l for l in registry.read(s.approval / "decisions.jsonl")["lines"] if l.get("event") == "approuvée"]
    assert [d["intention_id"] for d in decisions] == [s.proposal()["intention_id"]]
    assert s.double.envoyes[mid]["text"].startswith("<b>Ttttt</b>\n<b>#1 SOL · confirmed</b>")


def test_approve_is_refused_while_testnet_s_price_is_above_the_worst_entry(tmp_path):
    s = Scene(tmp_path, mark="111.50")                                   # worst entry 110.93
    s.tap("o", s.proposal()["message_id"])
    mid, _ = s.card()
    out = s.tap("a", mid)
    assert out["verdict"] != "décision approuvée" and "above the buy limit" in out["reponse"]
    assert registry.read(s.approval / "decisions.jsonl")["lines"] == () or not [
        l for l in registry.read(s.approval / "decisions.jsonl")["lines"] if l.get("event") == "approuvée"]


def test_a_recommendation_that_is_no_order_keeps_no_button(tmp_path):
    s = Scene(tmp_path, state={"open": False, "account": "0x1"})
    assert s.proposal()["network"] == "paper"
    s.tap("o", s.proposal()["message_id"])
    _, card = s.card()
    assert card["reply_markup"] is None and "No order can be sent: Testnet orders are not authorized." in card["text"]


def desk(s, tmp_path):
    from openinterests.research.momentum_breakout.web_decide import Desk, Sessions
    return Desk(s.service, Sessions(tmp_path / "sessions.json", clock=lambda: s.t))


def test_on_the_page_approve_then_confirm_writes_one_decision(tmp_path):
    """Lot 3, the web: the recommendation's page decides through the same desk as a plan's — the
    press IS a press on its Telegram card."""
    s = Scene(tmp_path)
    d = desk(s, tmp_path)
    st = d.state(SOL["id"])
    assert st["panel"] == "to_decide" and st["refusal"] is None and "<span>Entry</span>" in st["rows"]
    assert d.press(SOL["id"], "approve")["state"]["panel"] == "confirming"
    out = d.press(SOL["id"], "confirm", quote_at=d.state(SOL["id"])["quote"]["id"])
    assert out["ok"] and out["state"]["panel"] == "approved"
    decisions = [l for l in registry.read(s.approval / "decisions.jsonl")["lines"] if l.get("event") == "approuvée"]
    assert [x["intention_id"] for x in decisions] == [s.proposal()["intention_id"]]


def test_on_the_page_a_recommendation_that_is_no_order_says_why_and_decides_nothing(tmp_path):
    s = Scene(tmp_path, state={"open": False, "account": "0x1"})
    d = desk(s, tmp_path)
    st = d.state(SOL["id"])
    assert st["panel"] == "recommendation" and "orders are not authorized" in st["say"]
    assert st["short"] == "Orders are not authorized (no authorization)"
    out = d.press(SOL["id"], "approve")
    assert out["ok"] is False and "Recommendation only" in out["say"]
    assert d.state("nope--X-1") == {"panel": "none"}


def test_a_recommendation_no_order_on_an_open_campaign_says_its_own_reason(tmp_path):
    """ZEC, 2026-10-16 (rejected-breakout-long): « the size at $5.00 risk rounds to zero on this contract » made it
    a recommendation while the campaign was open, the contract listed and no trade in flight — the page's state
    then raised NameError (« State unreadable »), its reason unread. It says the reason it was proposed with."""
    from tests.test_recommendations_telegram import rec

    class Whole(Scene):                                  # a contract traded in whole units, as ZEC's size rounds
        def info(self, body):
            got = Scene.info(self, body)
            if body["type"] in ("meta", "metaAndAssetCtxs"):
                meta = {"universe": [{"name": "SOL", "szDecimals": 0, "maxLeverage": 10, "marginTableId": 10}]}
                return meta if body["type"] == "meta" else (meta, got[1])
            return got
    wide = rec("SOL", "110.93", "100.00", "132.79", "0.46", "5.00")             # $5 at risk: 0.46 SOL, rounds to 0
    s = Whole(tmp_path, rec=wide)
    assert s.proposal()["network"] == "paper" and "rounds to zero" in s.proposal()["order_type"]
    d = desk(s, tmp_path)
    st = d.state(wide["id"])
    why = tg.no_order_reason(s.proposal())
    assert st["panel"] == "recommendation" and st["say"] == f"Recommendation only — no order can be sent: {why}."
    assert st["short"] == why[:1].upper() + why[1:]
    out = d.press(wide["id"], "approve")
    assert out["ok"] is False and "Recommendation only" in out["say"]


def test_the_page_reads_testnet_once_for_a_few_seconds_and_the_capture_once_per_file(tmp_path):
    """Vincent, 2026-10-11: the web's trade button lagged (1.3 s on the VPS: two full Testnet reads, two capture
    reads per page). One Testnet read serves for TESTNET_FRESH_MS, dated when read — then up to DISPLAY_STALE_MS while
    it is read again in the background (Vincent, 2026-11-17); the capture is re-read only when its file changes."""
    from openinterests.market import capture
    s = Scene(tmp_path)
    calls, jobs = [], []
    #: THE NETWORK ITSELF (`_reader`): a display's answers are cached before it (2026-11-03, every display read)
    real = s.service._reader
    s.service._reader = lambda body: (calls.append(body["type"]), real(body))[1]
    s.service.spawn = jobs.append                                       # the background refreshes kept, not run
    d = desk(s, tmp_path)
    d.state(SOL["id"]); d.state(SOL["id"])
    assert calls.count("metaAndAssetCtxs") == 1 and jobs == []
    s.t += S.TESTNET_FRESH_MS // 1000 + 1
    d.state(SOL["id"])
    assert calls.count("metaAndAssetCtxs") == 1 and jobs                # served at once, refreshed in the background
    s.t += S.DISPLAY_STALE_MS // 1000
    d.state(SOL["id"])
    assert calls.count("metaAndAssetCtxs") == 2                         # older than a display serves: read now
    reads = []
    real_latest = capture.latest
    capture.latest = lambda *a, **k: (reads.append(1), real_latest(*a, **k))[1]
    try:
        s.service._capture_seen = (None, None)
        d.state(SOL["id"]); d.state(SOL["id"])
        assert len(reads) == 1
        capture_at(s.root, s.t * 1000 - 1000, SOL="110.30")                 # the file changes
        d.state(SOL["id"])
        assert len(reads) == 2
    finally:
        capture.latest = real_latest


def test_a_press_always_reads_testnet_afresh(tmp_path):
    """The display's cache never serves a press: Confirm a second after Approve reads Testnet again."""
    s = Scene(tmp_path)
    calls = []
    #: THE NETWORK ITSELF (`_reader`): a display's answers are cached before it (2026-11-03, every display read)
    real = s.service._reader
    s.service._reader = lambda body: (calls.append(body["type"]), real(body))[1]
    d = desk(s, tmp_path)
    d.state(SOL["id"])
    n = calls.count("metaAndAssetCtxs")
    d.press(SOL["id"], "approve")
    assert calls.count("metaAndAssetCtxs") > n
