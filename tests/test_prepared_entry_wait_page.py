"""A WAIT'S PAGE (Mainnet readiness plan, M3, lot P4; restitution 35 §3ter B and C, Vincent's simplification of
2026-10-19): Markets › Watching opens it; its card says the wait — the price and the moment once in Entry, B's caps
(Risk at most, Max size, Target « 2R from the fill »), C's exact limit and its RR there; Why says what must happen and
what ends it; the header its state and its one deadline. Approve proposes it on the page — its ONE Telegram message is
its card, sent silently and armed —, Confirm authorises it: nothing is sent before its trigger."""
from __future__ import annotations

import json
from decimal import Decimal as D

from openinterests.research import recommendations as recs
from openinterests.research.machine.l4 import registry
from openinterests.research.momentum_breakout import pages, trade_view, ui
from tests.test_prepared_entry_trigger_send import WaitTN
from tests.test_wiring_frontier import sdk_types  # noqa: F401 - fixture

WORDS = {"words": "1H close > 6-candle high", "timeframe": "1h", "invalid": "4H close < signal candle"}


def a_wait(tmp_path, order=None):
    s = WaitTN(tmp_path, order=order, propose=False)
    w = dict(s.w, waiting=dict(s.w["waiting"], **WORDS))
    recs.write_waiting(s.tn.sc.root, w)
    s.w = w
    return s


def desk(s):
    from openinterests.research.momentum_breakout.web_decide import Desk, Sessions
    return Desk(s.tn.sc.service, Sessions(s.tn.sc.root / "sessions.json", clock=lambda: s.tn.sc.t))


def fiche_of(s):
    [f] = pages.wait_fiches(s.tn.sc.root, s.tn.sc.approval, s.tn.sc.t * 1000)
    return f


def card(s):
    from openinterests.research.momentum_breakout import profile
    from openinterests.research.momentum_breakout import telegram as tg
    f = profile.attach(s.tn.sc.root, fiche_of(s))                                   # as the pages attach it
    o = f["wait"].get("order")
    n = tg.numbers(f, price=None if o is None else (D(o["price"]), s.tn.sc.t * 1000))
    return trade_view.decide_card(f, n, base=None)


def test_a_watching_row_opens_its_wait_s_page_and_markets_lists_no_wait(tmp_path, sdk_types):
    s = a_wait(tmp_path)
    root = s.tn.sc.root
    view = {"rows": [{"coin": "COINA", "strategy": "Fade", "strategy_id": s.w["strategy"]["id"], "pair": "4H → 1H",
                      "waits": WORDS["words"], "invalidation": WORDS["invalid"], "until_ms": s.tn.sc.t * 1000 + 9 * 3_600_000,
                      "unit": "4H", "step_ms": 14_400_000}]}
    (root / "recommendations" / "watching.json").write_text(json.dumps(view))
    [row] = pages._watching(root, s.tn.sc.t * 1000)
    assert row["href"] == ui.wait_href(s.w["id"]) == "/wait/fade-coina-cfg1-w"
    assert f'href="{row["href"]}"' in ui.watching_section([row], {})
    f = fiche_of(s)
    assert f["href"] == row["href"] and f["approval"] is None                       # no number before its proposal
    assert pages.rec_fiches(root, s.tn.sc.approval, s.tn.sc.t * 1000) == []          # never a row of Markets


def test_b_s_card_says_its_caps_and_its_moment_once(tmp_path, sdk_types):
    s = a_wait(tmp_path)
    html = card(s)
    assert "≤ $3.5333 · after the 1H close" in html                               # the cap: 3.45 + its share
    assert "2R from the fill" in html and "at most" in html and "Max size" in html
    assert "<span>RR</span>" not in html                                           # its Target is its rule
    assert html.count("after the 1H close") == 1


def test_c_s_card_says_its_exact_limit_and_its_rr_there(tmp_path, sdk_types):
    s = a_wait(tmp_path, order={"kind": "limit", "price": "3.30"})
    html = card(s)
    assert "$3.3000 · limit · after the 1H close" in html
    assert "<span>Size</span>" in html and "Max size" not in html and "at most" not in html
    f = fiche_of(s)
    rr = ui.rr_now(f, D("3.30"))
    assert f'<span>RR</span><b class="" data-q="rr">{rr}</b>' in html                # at its limit, fixed


def test_why_says_what_must_happen_and_what_ends_it_the_header_its_one_deadline(tmp_path, sdk_types):
    s = a_wait(tmp_path)
    f = fiche_of(s)
    head = trade_view.decide_status(f, own=None, now_ms=s.tn.sc.t * 1000)
    assert head.startswith('<span class="sg"><b>Waiting</b>') and "until" in head
    why = trade_view.why(None, "", wait=f["wait"])
    assert "Waits for" in why and "1H close &gt; 6-candle high · $3.4500" in why and "4H close &lt; signal candle" in why


def test_approve_proposes_the_wait_its_one_message_its_card_confirm_authorises_nothing_sent(tmp_path, sdk_types):
    s = a_wait(tmp_path)
    d, root, approval = desk(s), s.tn.sc.root, s.tn.sc.approval
    double = s.tn.sc.double
    st = d.state(s.w["id"])
    assert st["panel"] == "to_decide" and st["refusal"] is None
    before = len(double.envoyes)
    out = d.press(s.w["id"], "approve")
    assert out["ok"] and out["state"]["panel"] == "confirming", out
    assert len(double.envoyes) == before + 1                                         # ONE message: its card
    [mid] = list(double.envoyes)[before:]
    assert double.envoyes[mid]["silent"] is True
    [line] = [l for l in registry.read(approval / "intentions.jsonl")["lines"] if l.get("event") == "proposée"]
    assert line["send_after"] and line["tif"] == "Ioc" and "message_id" not in line
    [card] = [l for l in registry.read(approval / "cartes.jsonl")["lines"] if l.get("intention_id") == line["intention_id"]]
    assert card["message_id"] == mid                                                 # the card a press is judged on
    out = d.press(s.w["id"], "confirm", quote_at=d.state(s.w["id"])["quote"]["id"])
    assert out["ok"] and out["state"]["panel"] == "approved"
    assert recs.authorised(root, approval, s.w) == line["intention_id"]
    assert len(double.envoyes) == before + 1                                         # still the one card
    s.tn.cycle()
    assert s.entries() == []                                                         # nothing before its trigger


def test_a_wait_whose_figures_moved_is_proposed_anew_at_approve(tmp_path, sdk_types):
    s = a_wait(tmp_path)
    d, approval = desk(s), s.tn.sc.approval
    assert d.press(s.w["id"], "approve")["ok"]
    w = dict(s.w, stop="3.10")                                                       # the engine refreshed it
    recs.write_waiting(s.tn.sc.root, w)
    assert d.state(s.w["id"])["panel"] == "to_decide"
    assert d.press(s.w["id"], "approve")["ok"]
    lines = registry.read(approval / "intentions.jsonl")["lines"]
    first, second = [l["intention_id"] for l in lines if l.get("event") == "proposée"]
    assert any(l.get("event") == "invalidée" and l["intention_id"] == first for l in lines)


def test_a_wait_when_the_campaign_is_closed_says_why_and_proposes_nothing(tmp_path, sdk_types):
    s = a_wait(tmp_path)
    d = desk(s)
    s.tn.trader.close()
    st = s.tn.p["state"]
    doc = json.loads(st.read_text())
    st.write_text(json.dumps(dict(doc, open=False)))
    got = d.state(s.w["id"])
    assert got["panel"] == "to_decide" and "campaign is not open" in got["refusal"]
    out = d.press(s.w["id"], "approve")
    assert not out["ok"] and "campaign is not open" in out["say"]
    assert not [l for l in registry.read(s.tn.sc.approval / "intentions.jsonl")["lines"] if l.get("event") == "proposée"]
